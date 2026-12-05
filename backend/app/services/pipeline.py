from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.collectors import (
    RawCandidate,
    fetch_rss_candidates,
    fetch_web_search_candidates,
    fetch_x_candidates,
)
from app.collectors.base import coarse_match
from app.config import get_settings
from app.models import (
    DomainDigest,
    EnrichedItem,
    JobRun,
    JobStatus,
    MonitorDomain,
    NotificationKind,
    RawItem,
    WatchKeyword,
)
from app.services.deepseek import generate_domain_digest, judge_item, passes_verdict
from app.services.notify import WebNotifier

logger = logging.getLogger(__name__)
notifier = WebNotifier()


def _save_raw(db: Session, cand: RawCandidate, watch_id: int | None, domain_id: int | None) -> RawItem | None:
    item = RawItem(
        external_id=cand.external_id,
        source=cand.source,
        url=cand.url,
        title=cand.title,
        text=cand.text,
        author=cand.author,
        published_at=cand.published_at,
        watch_keyword_id=watch_id,
        domain_id=domain_id,
    )
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
        return item
    except IntegrityError:
        db.rollback()
        return None


def _collect_for_query(query: str, include_search: bool) -> list[RawCandidate]:
    settings = get_settings()
    limit = settings.max_items_per_keyword
    seen: set[str] = set()
    out: list[RawCandidate] = []

    for cand in fetch_x_candidates(query, limit=limit):
        if cand.external_id not in seen:
            seen.add(cand.external_id)
            out.append(cand)
    for cand in fetch_rss_candidates(query, limit=limit):
        if cand.external_id not in seen:
            seen.add(cand.external_id)
            out.append(cand)
    if include_search:
        for cand in fetch_web_search_candidates(query, limit=min(8, limit)):
            if cand.external_id not in seen:
                seen.add(cand.external_id)
                out.append(cand)
    return out


def run_watch_job(db: Session) -> JobRun:
    settings = get_settings()
    run = JobRun(job_type="watch", status=JobStatus.RUNNING.value, message="")
    db.add(run)
    db.commit()
    db.refresh(run)

    watches = db.scalars(select(WatchKeyword).where(WatchKeyword.enabled.is_(True))).all()
    stats = {"watches": len(watches), "new_items": 0, "notifications": 0, "errors": []}

    try:
        for watch in watches:
            candidates = _collect_for_query(watch.keyword, include_search=True)
            for cand in candidates:
                if not coarse_match(watch.keyword, cand.title, cand.text):
                    continue
                raw = _save_raw(db, cand, watch.id, None)
                if raw is None:
                    continue
                stats["new_items"] += 1
                verdict = judge_item(watch.keyword, cand.title, cand.text, cand.source, cand.url)
                enriched = EnrichedItem(
                    raw_item_id=raw.id,
                    is_relevant=verdict.is_relevant,
                    relevance_score=verdict.relevance_score,
                    authenticity_score=verdict.authenticity_score,
                    flags_json=json.dumps(verdict.flags, ensure_ascii=False),
                    summary_zh=verdict.summary_zh,
                    reason_zh=verdict.reason_zh,
                    ai_payload_json=verdict.model_dump_json(),
                )
                db.add(enriched)
                db.commit()
                db.refresh(enriched)

                if passes_verdict(verdict):
                    notifier.send(
                        db,
                        NotificationKind.KEYWORD_HIT,
                        title=f"「{watch.keyword}」命中：{verdict.summary_zh or cand.title}",
                        body=verdict.reason_zh or cand.text[:500],
                        url=cand.url,
                        enriched_item_id=enriched.id,
                    )
                    stats["notifications"] += 1

        run.status = JobStatus.SUCCESS.value
        run.message = f"watch job done: {stats}"
    except Exception as exc:  # noqa: BLE001
        logger.exception("watch job failed")
        run.status = JobStatus.FAILED.value
        run.message = str(exc)
        stats["errors"].append(str(exc))

    run.meta_json = json.dumps(
        {"prompt_version": settings.prompt_version, **stats},
        ensure_ascii=False,
    )
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run


def run_domain_job(db: Session) -> JobRun:
    settings = get_settings()
    run = JobRun(job_type="domain", status=JobStatus.RUNNING.value, message="")
    db.add(run)
    db.commit()
    db.refresh(run)

    now = datetime.now(timezone.utc)
    domains = db.scalars(select(MonitorDomain).where(MonitorDomain.enabled.is_(True))).all()
    stats = {"domains": len(domains), "digests": 0, "errors": []}

    try:
        for domain in domains:
            if domain.last_run_at:
                elapsed_min = (now - domain.last_run_at.replace(tzinfo=timezone.utc)).total_seconds() / 60
                if elapsed_min < domain.interval_minutes:
                    continue

            candidates = _collect_for_query(domain.query_scope, include_search=False)
            saved: list[dict] = []
            for cand in candidates[: settings.max_items_per_keyword * 2]:
                raw = _save_raw(db, cand, None, domain.id)
                if raw is None and cand.url:
                    continue
                saved.append(
                    {
                        "title": cand.title,
                        "text": cand.text[:500],
                        "url": cand.url,
                        "source": cand.source,
                    }
                )

            digest_payload = generate_domain_digest(domain.query_scope, saved)
            digest = DomainDigest(
                domain_id=domain.id,
                topics_json=json.dumps(digest_payload, ensure_ascii=False),
            )
            db.add(digest)
            domain.last_run_at = now
            db.commit()
            db.refresh(digest)
            stats["digests"] += 1

            topics = digest_payload.get("topics") or []
            if topics:
                lines = [f"- {t.get('title_zh', '')}: {t.get('one_liner', '')}" for t in topics[:5]]
                notifier.send(
                    db,
                    NotificationKind.DOMAIN_DIGEST,
                    title=f"领域简报 · {domain.name}",
                    body="\n".join(lines),
                    url="",
                    domain_digest_id=digest.id,
                )

        run.status = JobStatus.SUCCESS.value
        run.message = f"domain job done: {stats}"
    except Exception as exc:  # noqa: BLE001
        logger.exception("domain job failed")
        run.status = JobStatus.FAILED.value
        run.message = str(exc)
        stats["errors"].append(str(exc))

    run.meta_json = json.dumps(
        {"prompt_version": settings.prompt_version, **stats},
        ensure_ascii=False,
    )
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run
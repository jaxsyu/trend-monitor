from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import DomainDigest, EnrichedItem, JobRun, MonitorDomain, Notification, RawItem, WatchKeyword
from app.collectors.official_accounts import is_official_handle
from app.schemas import (
    DashboardStats,
    DomainCreate,
    DomainOut,
    DomainPatch,
    EngagementOut,
    EnrichedFeedItem,
    FeedPage,
    HealthOut,
    JobRunOut,
    JobTriggerRequest,
    NotificationOut,
    NotificationPage,
    WatchCreate,
    WatchOut,
    WatchPatch,
)
from app.services.notify import subscribe, unsubscribe
from app.services.pipeline import run_domain_job, run_watch_job
from app.services.time_cn import cn_today_start_naive_utc

router = APIRouter(prefix="/api/v1")

FEED_SORTS = frozenset(
    {"fetched_desc", "fetched_asc", "published_desc", "published_asc", "relevance_desc", "relevance_asc"}
)


def _feed_item_from_row(db: Session, en: EnrichedItem) -> EnrichedFeedItem:
    raw = en.raw_item
    watch_kw = db.get(WatchKeyword, raw.watch_keyword_id) if raw.watch_keyword_id else None
    domain = db.get(MonitorDomain, raw.domain_id) if raw.domain_id else None
    flags = json.loads(en.flags_json or "[]")
    ai_payload = json.loads(en.ai_payload_json or "{}")
    metrics_raw = json.loads(getattr(raw, "metrics_json", None) or "{}")
    engagement = None
    if isinstance(metrics_raw, dict) and metrics_raw:
        engagement = EngagementOut.model_validate(metrics_raw)
    return EnrichedFeedItem(
        id=en.id,
        source=raw.source,
        author=raw.author or "",
        url=raw.url,
        title=raw.title,
        summary_zh=en.summary_zh,
        relevance_score=en.relevance_score,
        keyword_mentioned=bool(ai_payload.get("keyword_mentioned")),
        relation_zh=str(ai_payload.get("relation_zh") or en.reason_zh or ""),
        flags=flags,
        published_at=raw.published_at,
        fetched_at=raw.fetched_at,
        engagement=engagement,
        is_official=raw.source == "x" and is_official_handle(raw.author or ""),
        created_at=en.created_at,
        watch_keyword=watch_kw.keyword if watch_kw else None,
        domain_name=domain.name if domain else None,
    )


def _detach_notifications_for_enriched(db: Session, enriched_ids: list[int]) -> None:
    if not enriched_ids:
        return
    db.execute(
        update(Notification)
        .where(Notification.enriched_item_id.in_(enriched_ids))
        .values(enriched_item_id=None)
    )


@router.get("/stats", response_model=DashboardStats)
def dashboard_stats(db: Session = Depends(get_db)) -> DashboardStats:
    today_start = cn_today_start_naive_utc()
    feed_base = (
        select(func.count(EnrichedItem.id))
        .join(RawItem, EnrichedItem.raw_item_id == RawItem.id)
        .where(EnrichedItem.is_relevant.is_(True))
    )
    feed_total = db.scalar(feed_base) or 0
    feed_today = (
        db.scalar(feed_base.where(EnrichedItem.created_at >= today_start)) or 0
    )
    watches_total = db.scalar(select(func.count(WatchKeyword.id))) or 0
    watches_enabled = db.scalar(select(func.count(WatchKeyword.id)).where(WatchKeyword.enabled.is_(True))) or 0
    notifications_unread = (
        db.scalar(select(func.count(Notification.id)).where(Notification.read.is_(False))) or 0
    )
    return DashboardStats(
        feed_total=feed_total,
        feed_today=feed_today,
        watches_enabled=watches_enabled,
        watches_total=watches_total,
        notifications_unread=notifications_unread,
    )


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)) -> HealthOut:
    settings = get_settings()
    last_watch = db.scalar(select(JobRun).where(JobRun.job_type == "watch").order_by(JobRun.id.desc()).limit(1))
    last_domain = db.scalar(select(JobRun).where(JobRun.job_type == "domain").order_by(JobRun.id.desc()).limit(1))
    return HealthOut(
        status="ok",
        watch_interval_minutes=settings.watch_interval_minutes,
        last_watch_job=JobRunOut.model_validate(last_watch) if last_watch else None,
        last_domain_job=JobRunOut.model_validate(last_domain) if last_domain else None,
    )


@router.get("/watches", response_model=list[WatchOut])
def list_watches(db: Session = Depends(get_db)) -> list[WatchOut]:
    rows = db.scalars(select(WatchKeyword).order_by(WatchKeyword.id.desc())).all()
    return [WatchOut.model_validate(r) for r in rows]


@router.post("/watches", response_model=WatchOut)
def create_watch(body: WatchCreate, db: Session = Depends(get_db)) -> WatchOut:
    kw = body.keyword.strip()
    existing = db.scalar(select(WatchKeyword).where(WatchKeyword.keyword == kw))
    if existing:
        return WatchOut.model_validate(existing)
    row = WatchKeyword(keyword=kw)
    db.add(row)
    db.commit()
    db.refresh(row)
    return WatchOut.model_validate(row)


@router.patch("/watches/{watch_id}", response_model=WatchOut)
def patch_watch(watch_id: int, body: WatchPatch, db: Session = Depends(get_db)) -> WatchOut:
    row = db.get(WatchKeyword, watch_id)
    if not row:
        raise HTTPException(404, "watch not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return WatchOut.model_validate(row)


@router.delete("/watches/{watch_id}")
def delete_watch(watch_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(WatchKeyword, watch_id)
    if not row:
        raise HTTPException(404, "watch not found")
    db.execute(
        update(RawItem).where(RawItem.watch_keyword_id == watch_id).values(watch_keyword_id=None)
    )
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.get("/domains", response_model=list[DomainOut])
def list_domains(db: Session = Depends(get_db)) -> list[DomainOut]:
    rows = db.scalars(select(MonitorDomain).order_by(MonitorDomain.id.desc())).all()
    return [DomainOut.model_validate(r) for r in rows]


@router.post("/domains", response_model=DomainOut)
def create_domain(body: DomainCreate, db: Session = Depends(get_db)) -> DomainOut:
    settings = get_settings()
    row = MonitorDomain(
        name=body.name.strip(),
        query_scope=body.query_scope.strip(),
        interval_minutes=body.interval_minutes or settings.domain_default_interval_minutes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return DomainOut.model_validate(row)


@router.patch("/domains/{domain_id}", response_model=DomainOut)
def patch_domain(domain_id: int, body: DomainPatch, db: Session = Depends(get_db)) -> DomainOut:
    row = db.get(MonitorDomain, domain_id)
    if not row:
        raise HTTPException(404, "domain not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return DomainOut.model_validate(row)


@router.delete("/domains/{domain_id}")
def delete_domain(domain_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(MonitorDomain, domain_id)
    if not row:
        raise HTTPException(404, "domain not found")
    digest_ids = db.scalars(select(DomainDigest.id).where(DomainDigest.domain_id == domain_id)).all()
    if digest_ids:
        db.execute(
            update(Notification)
            .where(Notification.domain_digest_id.in_(digest_ids))
            .values(domain_digest_id=None)
        )
        db.execute(delete(DomainDigest).where(DomainDigest.domain_id == domain_id))
    db.execute(update(RawItem).where(RawItem.domain_id == domain_id).values(domain_id=None))
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.get("/feed", response_model=FeedPage)
def feed(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    source: Optional[str] = None,
    watch_keyword: Optional[str] = None,
    today_only: bool = False,
    min_relevance: Optional[float] = Query(None, ge=0.0, le=1.0),
    sort: str = Query("fetched_desc"),
    db: Session = Depends(get_db),
) -> FeedPage:
    if sort not in FEED_SORTS:
        raise HTTPException(400, f"invalid sort, allowed: {sorted(FEED_SORTS)}")

    filters = [EnrichedItem.is_relevant.is_(True)]
    if source:
        filters.append(RawItem.source == source)
    if watch_keyword:
        kw = watch_keyword.strip()
        filters.append(WatchKeyword.keyword == kw)
    if today_only:
        filters.append(EnrichedItem.created_at >= cn_today_start_naive_utc())
    if min_relevance is not None:
        filters.append(EnrichedItem.relevance_score >= min_relevance)

    count_stmt = (
        select(func.count(EnrichedItem.id))
        .select_from(EnrichedItem)
        .join(RawItem, EnrichedItem.raw_item_id == RawItem.id)
    )
    if watch_keyword:
        count_stmt = count_stmt.join(WatchKeyword, RawItem.watch_keyword_id == WatchKeyword.id)
    count_stmt = count_stmt.where(*filters)
    total = db.scalar(count_stmt) or 0

    q = (
        select(EnrichedItem)
        .join(RawItem, EnrichedItem.raw_item_id == RawItem.id)
        .options(joinedload(EnrichedItem.raw_item))
        .where(*filters)
    )
    if watch_keyword:
        q = q.join(WatchKeyword, RawItem.watch_keyword_id == WatchKeyword.id)

    if sort == "fetched_desc":
        q = q.order_by(RawItem.fetched_at.desc(), EnrichedItem.id.desc())
    elif sort == "fetched_asc":
        q = q.order_by(RawItem.fetched_at.asc(), EnrichedItem.id.asc())
    elif sort == "published_desc":
        q = q.order_by(RawItem.published_at.desc().nulls_last(), EnrichedItem.id.desc())
    elif sort == "published_asc":
        q = q.order_by(RawItem.published_at.asc().nulls_first(), EnrichedItem.id.asc())
    elif sort == "relevance_desc":
        q = q.order_by(EnrichedItem.relevance_score.desc(), EnrichedItem.id.desc())
    else:
        q = q.order_by(EnrichedItem.relevance_score.asc(), EnrichedItem.id.asc())

    rows = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).unique().all()
    items = [_feed_item_from_row(db, en) for en in rows]
    return FeedPage(items=items, total=total, page=page, page_size=page_size)


@router.delete("/feed/{enriched_id}")
def delete_feed_item(enriched_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(EnrichedItem, enriched_id)
    if not row or not row.is_relevant:
        raise HTTPException(404, "feed item not found")
    _detach_notifications_for_enriched(db, [enriched_id])
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.delete("/feed")
def clear_feed(db: Session = Depends(get_db)) -> dict:
    ids = list(
        db.scalars(select(EnrichedItem.id).where(EnrichedItem.is_relevant.is_(True))).all()
    )
    _detach_notifications_for_enriched(db, ids)
    if ids:
        db.execute(delete(EnrichedItem).where(EnrichedItem.id.in_(ids)))
    db.commit()
    return {"ok": True, "count": len(ids)}


@router.get("/notifications", response_model=NotificationPage)
def list_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    read_filter: str = Query("all", pattern="^(all|unread|read)$"),
    db: Session = Depends(get_db),
) -> NotificationPage:
    filters = []
    if read_filter == "unread":
        filters.append(Notification.read.is_(False))
    elif read_filter == "read":
        filters.append(Notification.read.is_(True))

    count_stmt = select(func.count(Notification.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = db.scalar(count_stmt) or 0

    q = select(Notification).order_by(Notification.id.desc())
    if filters:
        q = q.where(*filters)
    rows = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).all()
    return NotificationPage(
        items=[NotificationOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/notifications/{note_id}/read", response_model=NotificationOut)
def mark_read(note_id: int, db: Session = Depends(get_db)) -> NotificationOut:
    row = db.get(Notification, note_id)
    if not row:
        raise HTTPException(404, "notification not found")
    row.read = True
    db.commit()
    db.refresh(row)
    return NotificationOut.model_validate(row)


@router.post("/notifications/read-all")
def mark_all_read(db: Session = Depends(get_db)) -> dict:
    notes = db.scalars(select(Notification).where(Notification.read.is_(False))).all()
    for n in notes:
        n.read = True
    db.commit()
    return {"ok": True, "count": len(notes)}


@router.delete("/notifications/{note_id}")
def delete_notification(note_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.get(Notification, note_id)
    if not row:
        raise HTTPException(404, "notification not found")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.delete("/notifications")
def clear_notifications(db: Session = Depends(get_db)) -> dict:
    count = db.scalar(select(func.count(Notification.id))) or 0
    db.execute(delete(Notification))
    db.commit()
    return {"ok": True, "count": count}


@router.get("/notifications/stream")
async def notifications_stream():
    queue = subscribe()

    async def event_gen():
        try:
            yield "data: {\"type\":\"connected\"}\n\n"
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield f"data: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield "data: {\"type\":\"ping\"}\n\n"
        finally:
            unsubscribe(queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/jobs", response_model=list[JobRunOut])
def list_jobs(db: Session = Depends(get_db)) -> list[JobRunOut]:
    rows = db.scalars(select(JobRun).order_by(JobRun.id.desc()).limit(30)).all()
    return [JobRunOut.model_validate(r) for r in rows]


@router.post("/jobs/run")
def trigger_job(body: JobTriggerRequest, db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    token = settings.job_trigger_token.strip()
    if token and body.token != token:
        raise HTTPException(403, "invalid job token")

    runs = []
    if body.job_type in ("all", "watch"):
        runs.append(run_watch_job(db))
    if body.job_type in ("all", "domain"):
        runs.append(run_domain_job(db))
    return {
        "ok": True,
        "runs": [JobRunOut.model_validate(r).model_dump() for r in runs],
        "triggered_at": datetime.now(timezone.utc).isoformat(),
    }
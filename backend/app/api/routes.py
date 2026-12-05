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
from app.schemas import (
    DomainCreate,
    DomainOut,
    DomainPatch,
    EnrichedFeedItem,
    FeedPage,
    HealthOut,
    JobRunOut,
    JobTriggerRequest,
    NotificationOut,
    WatchCreate,
    WatchOut,
)
from app.services.notify import subscribe, unsubscribe
from app.services.pipeline import run_domain_job, run_watch_job

router = APIRouter(prefix="/api/v1")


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
    db: Session = Depends(get_db),
) -> FeedPage:
    q = (
        select(EnrichedItem)
        .join(RawItem, EnrichedItem.raw_item_id == RawItem.id)
        .options(joinedload(EnrichedItem.raw_item))
        .where(EnrichedItem.is_relevant.is_(True))
        .order_by(EnrichedItem.id.desc())
    )
    if source:
        q = q.where(RawItem.source == source)
    count_stmt = (
        select(func.count(EnrichedItem.id))
        .join(RawItem, EnrichedItem.raw_item_id == RawItem.id)
        .where(EnrichedItem.is_relevant.is_(True))
    )
    if source:
        count_stmt = count_stmt.where(RawItem.source == source)
    total = db.scalar(count_stmt) or 0
    rows = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).unique().all()

    items: list[EnrichedFeedItem] = []
    for en in rows:
        raw = en.raw_item
        watch_kw = db.get(WatchKeyword, raw.watch_keyword_id) if raw.watch_keyword_id else None
        domain = db.get(MonitorDomain, raw.domain_id) if raw.domain_id else None
        flags = json.loads(en.flags_json or "[]")
        ai_payload = json.loads(en.ai_payload_json or "{}")
        items.append(
            EnrichedFeedItem(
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
                created_at=en.created_at,
                watch_keyword=watch_kw.keyword if watch_kw else None,
                domain_name=domain.name if domain else None,
            )
        )
    return FeedPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    q = select(Notification).order_by(Notification.id.desc())
    if unread_only:
        q = q.where(Notification.read.is_(False))
    rows = db.scalars(q.limit(100)).all()
    return [NotificationOut.model_validate(r) for r in rows]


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
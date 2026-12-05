from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import get_settings
from app.database import SessionLocal
from app.services.pipeline import run_domain_job, run_watch_job

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _run_watch_wrapper() -> None:
    db = SessionLocal()
    try:
        run_watch_job(db)
    finally:
        db.close()


def _run_domain_wrapper() -> None:
    db = SessionLocal()
    try:
        run_domain_job(db)
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    settings = get_settings()
    if _scheduler and _scheduler.running:
        return _scheduler

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        _run_watch_wrapper,
        IntervalTrigger(minutes=settings.watch_interval_minutes),
        id="watch_job",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    _scheduler.add_job(
        _run_domain_wrapper,
        IntervalTrigger(minutes=15),
        id="domain_job_tick",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    _scheduler.start()
    logger.info(
        "Scheduler started (watch every %s min, domain tick every 15 min)",
        settings.watch_interval_minutes,
    )
    return _scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None
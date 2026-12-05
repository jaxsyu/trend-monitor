from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

from app.collectors.base import RawCandidate
from app.collectors.url_policy import REFERENCE, is_reference_url
from app.config import get_settings

logger = logging.getLogger(__name__)

_DROP_STATS: dict[str, int] = {}


def reset_drop_stats() -> None:
    _DROP_STATS.clear()


def consume_drop_stats() -> dict[str, int]:
    out = dict(_DROP_STATS)
    reset_drop_stats()
    return out


def _record(reason: str) -> None:
    _DROP_STATS[reason] = _DROP_STATS.get(reason, 0) + 1


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _max_age() -> timedelta:
    days = get_settings().max_content_age_days
    return timedelta(days=days)


def _normalize_dt(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_within_freshness(published_at: datetime | None, *, source: str) -> bool:
    """10 天窗口：有发布时间则校验；搜索类无日期时放行（由搜索引擎时效隐含，不写假日期）。"""
    if published_at is None:
        return source.startswith("search_")
    dt = _normalize_dt(published_at)
    if dt is None:
        return source.startswith("search_")
    # bilibili / rss / x 必须有真实发布时间且在窗口内
    return _utc_now() - dt <= _max_age()


def prefilter_candidate(cand: RawCandidate) -> bool:
    """Return True if candidate should be kept."""
    settings = get_settings()

    if is_reference_url(cand.url, cand.title, cand.text):
        _record("dropped_reference_url")
        return False

    if cand.content_kind == REFERENCE:
        _record("dropped_reference_kind")
        return False

    if cand.source == "x":
        if cand.is_reply:
            _record("dropped_x_reply")
            return False
        if not cand.is_official:
            likes_ok = cand.like_count is not None and cand.like_count >= settings.x_min_likes
            views_ok = cand.view_count is not None and cand.view_count >= settings.x_min_views
            # API 常缺浏览量：点赞达标时可不强制 view（大 V / 创作者推文）
            if not likes_ok:
                _record("dropped_x_low_likes")
                return False
            if cand.view_count is not None and not views_ok:
                _record("dropped_x_low_views")
                return False

    if not is_within_freshness(cand.published_at, source=cand.source):
        _record("dropped_stale_or_undated")
        return False

    return True


_DATE_PATTERNS = [
    re.compile(r"(\d{4})[年/-](\d{1,2})[月/-](\d{1,2})"),
    re.compile(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})", re.I),
    re.compile(r"(\d+)\s*天前"),
    re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*ago", re.I),
    re.compile(r"(\d+)\s*小时前"),
]


def parse_date_from_text(text: str) -> datetime | None:
    if not text:
        return None
    month_map = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    m = _DATE_PATTERNS[0].search(text)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
        except ValueError:
            pass
    m = _DATE_PATTERNS[1].search(text)
    if m:
        mon = month_map.get(m.group(2).lower()[:3], 0)
        if mon:
            try:
                return datetime(int(m.group(3)), mon, int(m.group(1)), tzinfo=timezone.utc)
            except ValueError:
                pass
    m = _DATE_PATTERNS[2].search(text)
    if m:
        return _utc_now() - timedelta(days=int(m.group(1)))
    m = _DATE_PATTERNS[3].search(text)
    if m:
        return _utc_now() - timedelta(hours=int(m.group(1)))
    m = _DATE_PATTERNS[4].search(text)
    if m:
        return _utc_now() - timedelta(hours=int(m.group(1)))
    return None
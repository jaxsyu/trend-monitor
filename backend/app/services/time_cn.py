from __future__ import annotations

from datetime import datetime, timedelta, timezone

TZ_CN = timezone(timedelta(hours=8))


def cn_today_start_naive_utc() -> datetime:
    """北京时间当日 0 点，转为 naive UTC（与 SQLite 存储一致）。"""
    now_cn = datetime.now(TZ_CN)
    start_cn = now_cn.replace(hour=0, minute=0, second=0, microsecond=0)
    return start_cn.astimezone(timezone.utc).replace(tzinfo=None)
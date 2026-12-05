from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse

import yaml

from app.config import get_settings

REFERENCE = "reference"
NEWS = "news"
SOCIAL = "social"
UNKNOWN = "unknown"


@lru_cache
def _load_policy() -> dict:
    settings = get_settings()
    path = settings.url_policy_path
    if not path.exists():
        return {"blocked_domains": [], "blocked_path_fragments": [], "blocked_title_keywords": []}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {"blocked_domains": [], "blocked_path_fragments": [], "blocked_title_keywords": []}


def classify_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    path = urlparse(url).path.lower()
    if host.startswith("www."):
        host = host[4:]

    if "weibo.com" in host or "weibo.cn" in host:
        return SOCIAL
    if "bilibili.com" in host:
        return SOCIAL
    if "x.com" in host or "twitter.com" in host:
        return SOCIAL
    return UNKNOWN


def is_reference_url(url: str, title: str = "", snippet: str = "") -> bool:
    policy = _load_policy()
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.lower()

    for blocked in policy.get("blocked_domains") or []:
        b = str(blocked).lower()
        if host == b or host.endswith("." + b):
            return True

    for frag in policy.get("blocked_path_fragments") or []:
        if str(frag).lower() in path:
            return True

    blob = f"{title} {snippet}".lower()
    for kw in policy.get("blocked_title_keywords") or []:
        if str(kw).lower() in blob:
            return True
    return False
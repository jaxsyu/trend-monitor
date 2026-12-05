from __future__ import annotations

import logging
import random
import time
from datetime import datetime, timezone
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup

from app.collectors.base import RawCandidate
from app.config import get_settings

logger = logging.getLogger(__name__)

_last_search_at: dict[str, float] = {}


def fetch_web_search_candidates(keyword: str, limit: int = 8) -> list[RawCandidate]:
    settings = get_settings()
    key = keyword.lower().strip()
    now = time.monotonic()
    last = _last_search_at.get(key, 0)
    min_gap = settings.web_search_min_interval_seconds + random.uniform(0, 5)
    if now - last < min_gap:
        logger.info("Web search throttled for keyword=%s", keyword)
        return []

    _last_search_at[key] = now
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(keyword)}"
    headers = {
        "User-Agent": "TrendMonitor/1.0 (personal research; +local)",
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
    }

    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            html = resp.text
    except Exception as exc:  # noqa: BLE001
        logger.warning("Web search failed for %s: %s", keyword, exc)
        return []

    soup = BeautifulSoup(html, "html.parser")
    results: list[RawCandidate] = []
    for result in soup.select("div.result"):
        link_tag = result.select_one("a.result__a")
        if not link_tag:
            continue
        title = link_tag.get_text(strip=True)
        href = link_tag.get("href") or ""
        if not href or not title:
            continue
        snippet_tag = result.select_one("a.result__snippet") or result.select_one("div.result__snippet")
        snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
        external_id = f"search:{RawCandidate.url_hash(href)}"
        results.append(
            RawCandidate(
                external_id=external_id,
                source="web_search",
                url=href,
                title=title,
                text=snippet,
                author="web",
                published_at=datetime.now(timezone.utc),
            )
        )
        if len(results) >= limit:
            break
    return results
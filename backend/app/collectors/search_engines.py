from __future__ import annotations

import logging
import random
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus, unquote, urlparse, parse_qs

import httpx
from bs4 import BeautifulSoup

from app.collectors.base import RawCandidate
from app.collectors.prefilter import parse_date_from_text
from app.collectors.search_url_rules import search_result_allowed, source_for_news_url
from app.collectors.url_policy import is_reference_url
from app.config import get_settings

logger = logging.getLogger(__name__)

_last_fetch_at: dict[str, float] = {}


def _throttle_key(engine: str, keyword: str) -> str:
    """一轮采集内同一关键词+引擎只限频一次，避免各 plan 互相挤掉。"""
    return f"{engine}:{keyword.lower().strip()}"


def _should_throttle(key: str) -> bool:
    settings = get_settings()
    now = time.monotonic()
    last = _last_fetch_at.get(key)
    min_gap = settings.web_search_min_interval_seconds + random.uniform(0, 5)
    if last is not None and now - last < min_gap:
        return True
    _last_fetch_at[key] = now
    return False


def _unwrap_ddg_href(href: str) -> str:
    if "uddg=" in href:
        parsed = urlparse(href)
        qs = parse_qs(parsed.query)
        uddg = qs.get("uddg", [""])[0]
        if uddg:
            return unquote(uddg)
    return href


class SearchEngine(ABC):
    name: str

    @abstractmethod
    def search(self, query: str, *, limit: int) -> list[tuple[str, str, str]]:
        """Return list of (title, url, snippet)."""


class DuckDuckGoEngine(SearchEngine):
    name = "duckduckgo"

    def search(self, query: str, *, limit: int) -> list[tuple[str, str, str]]:
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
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
            logger.warning("DuckDuckGo search failed: %s", exc)
            return []

        soup = BeautifulSoup(html, "html.parser")
        rows: list[tuple[str, str, str]] = []
        for result in soup.select("div.result"):
            link_tag = result.select_one("a.result__a")
            if not link_tag:
                continue
            title = link_tag.get_text(strip=True)
            href = _unwrap_ddg_href(link_tag.get("href") or "")
            if not href or not title:
                continue
            snippet_tag = result.select_one("a.result__snippet") or result.select_one("div.result__snippet")
            snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
            rows.append((title, href, snippet))
            if len(rows) >= limit:
                break
        return rows


class BingEngine(SearchEngine):
    name = "bing"

    def search(self, query: str, *, limit: int) -> list[tuple[str, str, str]]:
        url = f"https://www.bing.com/search?q={quote_plus(query)}&setlang=zh-Hans"
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; TrendMonitor/1.0; +local)",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        try:
            with httpx.Client(timeout=25.0, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
                resp.raise_for_status()
                html = resp.text
        except Exception as exc:  # noqa: BLE001
            logger.warning("Bing search failed: %s", exc)
            return []

        soup = BeautifulSoup(html, "html.parser")
        rows: list[tuple[str, str, str]] = []
        for block in soup.select("li.b_algo"):
            h2 = block.select_one("h2 a")
            if not h2:
                continue
            title = h2.get_text(strip=True)
            href = h2.get("href") or ""
            snippet_tag = block.select_one("div.b_caption p") or block.select_one("p")
            snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
            if title and href:
                rows.append((title, href, snippet))
            if len(rows) >= limit:
                break
        return rows


def get_engines() -> list[SearchEngine]:
    settings = get_settings()
    mapping = {"duckduckgo": DuckDuckGoEngine(), "bing": BingEngine()}
    engines: list[SearchEngine] = []
    for name in settings.search_engines.split(","):
        eng = mapping.get(name.strip().lower())
        if eng:
            engines.append(eng)
    return engines or [DuckDuckGoEngine()]


def rows_to_candidates(
    rows: list[tuple[str, str, str]],
    *,
    source: str,
    plan_id: str,
    content_kind: str,
) -> list[RawCandidate]:
    settings = get_settings()
    out: list[RawCandidate] = []
    for title, href, snippet in rows:
        if not search_result_allowed(href, plan_id):
            continue
        if is_reference_url(href, title, snippet):
            continue
        resolved_source = source if plan_id.startswith("site_") else source_for_news_url(href)
        published = parse_date_from_text(f"{title} {snippet}")
        if published is None:
            # 无日期且要求 10 天内：后续 prefilter 对 search_* 严格丢弃
            pass
        elif (datetime.now(timezone.utc) - published.replace(tzinfo=timezone.utc)) > timedelta(
            days=settings.max_content_age_days
        ):
            continue

        external_id = f"search:{RawCandidate.url_hash(href)}"
        out.append(
            RawCandidate(
                external_id=external_id,
                source=resolved_source,
                url=href,
                title=title,
                text=snippet,
                author="web",
                published_at=published,
                content_kind=content_kind,
                search_plan=plan_id,
            )
        )
    return out
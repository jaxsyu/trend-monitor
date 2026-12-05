from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

import feedparser
import yaml

from app.collectors.base import RawCandidate, terms_match_blob
from app.config import get_settings

if TYPE_CHECKING:
    from app.schemas import QueryExpansionJSON

logger = logging.getLogger(__name__)


def _load_feed_urls() -> list[tuple[str, str]]:
    settings = get_settings()
    feeds: list[tuple[str, str]] = []
    path = settings.feeds_yaml
    if path.exists():
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            for item in doc.get("feeds", []):
                if isinstance(item, dict) and item.get("url"):
                    feeds.append((str(item.get("name", "RSS")), str(item["url"])))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to parse feeds.yaml: %s", exc)

    extra = settings.extra_rss_feeds.strip()
    if extra:
        for url in extra.split(","):
            url = url.strip()
            if url:
                feeds.append(("Custom RSS", url))
    return feeds


def fetch_rss_candidates(
    keyword: str,
    limit: int = 20,
    expansion: QueryExpansionJSON | None = None,
) -> list[RawCandidate]:
    settings = get_settings()
    max_age = timedelta(days=settings.max_content_age_days)
    now = datetime.now(timezone.utc)
    kw = keyword.lower()
    results: list[RawCandidate] = []
    for feed_name, feed_url in _load_feed_urls():
        try:
            parsed = feedparser.parse(feed_url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("RSS fetch failed %s: %s", feed_url, exc)
            continue

        for entry in parsed.entries[:50]:
            title = (entry.get("title") or "").strip()
            summary = (entry.get("summary") or entry.get("description") or "").strip()
            link = (entry.get("link") or "").strip()
            if not link:
                continue
            terms = expansion.all_terms(keyword) if expansion else [kw]
            if kw and not terms_match_blob(terms, title, summary):
                continue
            external_id = f"rss:{RawCandidate.url_hash(link)}"
            published = None
            if entry.get("published_parsed"):
                try:
                    published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except (TypeError, ValueError):
                    published = None
            if published is None or now - published > max_age:
                continue
            results.append(
                RawCandidate(
                    external_id=external_id,
                    source="rss",
                    url=link,
                    title=title or link,
                    text=summary,
                    author=feed_name,
                    published_at=published,
                )
            )
            if len(results) >= limit:
                return results
    return results
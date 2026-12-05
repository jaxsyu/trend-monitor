from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx

from app.collectors.base import RawCandidate
from app.config import get_settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.twitterapi.io/twitter/tweet/advanced_search"


def fetch_x_candidates(query: str, limit: int = 15) -> list[RawCandidate]:
    settings = get_settings()
    api_key = settings.twitterapi_io_api_key.strip()
    if not api_key:
        logger.warning("TWITTERAPI_IO_API_KEY not set, skip X collector")
        return []

    params = {"query": query, "queryType": "Latest"}
    headers = {"X-API-Key": api_key}

    try:
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(BASE_URL, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.exception("X collector failed for query=%s: %s", query, exc)
        return []

    tweets = data.get("tweets") or data.get("data") or []
    if isinstance(tweets, dict):
        tweets = tweets.get("tweets") or []

    results: list[RawCandidate] = []
    for tw in tweets[:limit]:
        if not isinstance(tw, dict):
            continue
        tweet_id = str(tw.get("id") or tw.get("tweet_id") or "")
        if not tweet_id:
            continue
        user = tw.get("author") or tw.get("user") or {}
        username = (
            user.get("userName")
            or user.get("username")
            or user.get("screen_name")
            or tw.get("author_username")
            or ""
        )
        text = (tw.get("text") or tw.get("full_text") or "").strip()
        url = tw.get("url") or tw.get("twitterUrl")
        if not url and username:
            url = f"https://x.com/{username}/status/{tweet_id}"
        if not url:
            url = f"https://x.com/i/web/status/{tweet_id}"

        published = _parse_time(tw.get("createdAt") or tw.get("created_at"))
        title = text[:120] + ("…" if len(text) > 120 else "")
        results.append(
            RawCandidate(
                external_id=f"x:{tweet_id}",
                source="x",
                url=url,
                title=title or f"Tweet {tweet_id}",
                text=text,
                author=username,
                published_at=published,
            )
        )
    return results


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%a %b %d %H:%M:%S %z %Y"):
        try:
            dt = datetime.strptime(value, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None
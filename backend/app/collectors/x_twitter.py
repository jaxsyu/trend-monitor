from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

import httpx

from app.collectors.base import RawCandidate
from app.collectors.official_accounts import is_official_handle, official_handles_for_keyword
from app.config import get_settings

if TYPE_CHECKING:
    from app.schemas import QueryExpansionJSON

logger = logging.getLogger(__name__)

BASE_URL = "https://api.twitterapi.io/twitter/tweet/advanced_search"


def _int_field(data: dict, *keys: str) -> int | None:
    for key in keys:
        if key not in data or data[key] is None:
            continue
        try:
            return int(data[key])
        except (TypeError, ValueError):
            continue
    for nested in ("public_metrics", "metrics", "statistics"):
        sub = data.get(nested)
        if isinstance(sub, dict):
            val = _int_field(sub, *keys)
            if val is not None:
                return val
    return None


def _is_reply(tw: dict) -> bool:
    for key in (
        "inReplyToId",
        "in_reply_to_status_id",
        "inReplyToTweetId",
        "in_reply_to_tweet_id",
        "is_reply",
        "isReply",
    ):
        if tw.get(key):
            return True
    return bool(tw.get("referenced_tweets"))


def _since_clause() -> str:
    settings = get_settings()
    since = (datetime.now(timezone.utc) - timedelta(days=settings.max_content_age_days)).strftime(
        "%Y-%m-%d"
    )
    return f"since:{since}"


def _build_query(keyword: str, *, official: bool = False) -> str:
    settings = get_settings()
    if official:
        suffix = "-filter:replies"
        parts = [keyword.strip(), _since_clause(), suffix]
    else:
        suffix = settings.x_query_suffix.strip()
        parts = [keyword.strip(), _since_clause()]
        if suffix:
            parts.append(suffix)
    return " ".join(p for p in parts if p)


def _tweet_to_candidate(tw: dict, *, official: bool) -> RawCandidate | None:
    tweet_id = str(tw.get("id") or tw.get("tweet_id") or "")
    if not tweet_id:
        return None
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
    likes = _int_field(tw, "likeCount", "likes_count", "favorite_count", "likes", "like_count")
    views = _int_field(
        tw, "viewCount", "views", "impression_count", "view_count", "impressions"
    )
    retweets = _int_field(tw, "retweetCount", "retweet_count", "retweets")
    replies = _int_field(tw, "replyCount", "reply_count", "replies")
    is_off = official or is_official_handle(username)

    title = text[:120] + ("…" if len(text) > 120 else "")
    return RawCandidate(
        external_id=f"x:{tweet_id}",
        source="x",
        url=url,
        title=title or f"Tweet {tweet_id}",
        text=text,
        author=username,
        published_at=published,
        content_kind="social",
        view_count=views,
        like_count=likes,
        retweet_count=retweets,
        reply_count=replies,
        is_reply=_is_reply(tw),
        is_official=is_off,
    )


def _search_api(query: str, limit: int) -> list[dict]:
    settings = get_settings()
    sorsa = settings.sorsa_api_key.strip()
    api_key = sorsa or settings.twitterapi_io_api_key.strip()
    if not api_key:
        return []
    params = {"query": query, "queryType": "Latest"}
    try:
        with httpx.Client(timeout=30.0) as client:
            if sorsa:
                resp = client.post(
                    "https://api.sorsa.io/v3/search-tweets",
                    headers={"ApiKey": sorsa},
                    json={"query": query, "order": "latest"},
                    follow_redirects=False,
                )
            else:
                resp = client.get(BASE_URL, params=params, headers={"X-API-Key": api_key})
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("X collector failed for query=%s: %s", query, exc)
        return []

    if not isinstance(data, dict):
        return []
    if sorsa:
        rows = data.get("tweets")
        if not isinstance(rows, list):
            return []
        return [
            row for row in rows
            if isinstance(row, dict) and isinstance(row.get("user"), dict)
            and isinstance(row.get("full_text"), str) and row["full_text"].strip()
            and isinstance(row.get("created_at"), (str, type(None)))
            and str(row.get("id", "")).isdigit()
        ][: limit * 3]
    tweets = data.get("tweets") or data.get("data") or []
    if isinstance(tweets, dict):
        tweets = tweets.get("tweets") or []
    return [tw for tw in tweets if isinstance(tw, dict)][: limit * 3]


def fetch_x_candidates(
    query: str,
    limit: int = 15,
    expansion: QueryExpansionJSON | None = None,
) -> list[RawCandidate]:
    settings = get_settings()
    sorsa = settings.sorsa_api_key.strip()
    api_key = sorsa or settings.twitterapi_io_api_key.strip()
    if not api_key:
        logger.warning("No X search key set, skip X collector")
        return []

    seen: set[str] = set()
    results: list[RawCandidate] = []

    handle_pool: set[str] = set()
    if expansion:
        handle_pool.update(h.lower().lstrip("@") for h in expansion.x_handles)

    x_queries: list[str] = []
    if expansion and expansion.x_search_queries:
        x_queries.extend(expansion.x_search_queries)
    x_queries.append(query)
    x_queries = list(dict.fromkeys(q.strip() for q in x_queries if q.strip()))[:4]

    def _add_from_search(q: str, cap: int, *, official: bool) -> None:
        built = _build_query(q, official=official) if not q.lower().startswith("from:") else f"{q} {_since_clause()} -filter:replies"
        for tw in _search_api(built, cap):
            cand = _tweet_to_candidate(tw, official=official)
            if cand and cand.author.lower() in handle_pool:
                cand.is_official = True
            if cand is None or cand.external_id in seen:
                continue
            seen.add(cand.external_id)
            results.append(cand)
            if len(results) >= limit:
                return

    per_q = max(4, limit // max(1, len(x_queries)))
    for q in x_queries:
        if len(results) >= limit:
            break
        official = q.lower().startswith("from:")
        _add_from_search(q, per_q, official=official)

    if len(results) >= limit:
        return results[:limit]

    per_official = max(3, limit // 3)
    extra_handles = list(
        dict.fromkeys((expansion.x_handles if expansion else []) + official_handles_for_keyword(query))
    )
    for handle in extra_handles:
        if len(results) >= limit:
            break
        off_q = f"from:{handle.lstrip('@')}"
        _add_from_search(off_q, per_official, official=True)

    return results[:limit]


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

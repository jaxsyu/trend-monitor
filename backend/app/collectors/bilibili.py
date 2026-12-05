from __future__ import annotations

import html as html_lib
import logging
import re
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from urllib.parse import quote_plus

import httpx

from app.collectors.base import RawCandidate
from app.collectors.bilibili_wbi import search_videos_wbi
from app.config import get_settings

if TYPE_CHECKING:
    from app.schemas import QueryExpansionJSON

logger = logging.getLogger(__name__)

SEARCH_UPUSER = "https://search.bilibili.com/upuser"
_LAST_FETCH_AT: dict[str, float] = {}
_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_MID_RE = re.compile(r"space\.bilibili\.com/(\d+)")

_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://www.bilibili.com",
}


def _clean_text(text: str) -> str:
    unescaped = html_lib.unescape(text or "")
    unescaped = _TAG_RE.sub("", unescaped.replace(r"\u003C", "<").replace(r"\u003E", ">"))
    return unescaped.replace("\\n", "\n").replace("&quot;", '"').strip()


def _throttle(key: str) -> bool:
    settings = get_settings()
    now = time.monotonic()
    last = _LAST_FETCH_AT.get(key)
    if last is not None and now - last < settings.web_search_min_interval_seconds:
        return True
    _LAST_FETCH_AT[key] = now
    return False


def _upuser_queries(keyword: str, expansion: QueryExpansionJSON | None) -> list[str]:
    queries: list[str] = []
    if expansion:
        for alias in sorted(expansion.aliases, key=len, reverse=True):
            a = alias.strip()
            if len(a) >= 3 and a not in queries:
                queries.append(a)
    kw = keyword.strip()
    if kw and kw not in queries:
        queries.append(kw)
    return queries[:4]


def _card_name(client: httpx.Client, mid: str) -> str:
    try:
        data = client.get(
            f"https://api.bilibili.com/x/web-interface/card?mid={mid}",
            headers=_BROWSER_HEADERS,
        ).json()
        if data.get("code") == 0:
            return str((data.get("data") or {}).get("card", {}).get("name") or "")
    except Exception:
        pass
    return ""


def _name_matches_expansion(name: str, expansion: QueryExpansionJSON | None, keyword: str) -> bool:
    name_l = name.lower()
    if expansion:
        for term in expansion.all_terms(keyword):
            t = term.strip().lower()
            if len(t) >= 2 and t in name_l:
                return True
    kw = keyword.strip().lower()
    return len(kw) >= 2 and kw in name_l


def _resolve_up_mids(
    client: httpx.Client, keyword: str, expansion: QueryExpansionJSON | None
) -> dict[str, str]:
    """mid -> UP 显示名"""
    mids: dict[str, str] = {}
    if expansion:
        for mid in expansion.bilibili_mids:
            m = str(mid).strip()
            if m.isdigit():
                mids[m] = _card_name(client, m) or keyword

    for q in _upuser_queries(keyword, expansion):
        tkey = f"upuser:{q.lower()}"
        if _throttle(tkey):
            continue
        url = f"{SEARCH_UPUSER}?keyword={quote_plus(q)}"
        try:
            resp = client.get(url, headers=_BROWSER_HEADERS)
            resp.raise_for_status()
            found = _SPACE_MID_RE.findall(resp.text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Bilibili upuser search failed q=%s: %s", q, exc)
            continue
        for mid in found[:3]:
            if mid in mids:
                continue
            name = _card_name(client, mid)
            if name and _name_matches_expansion(name, expansion, keyword):
                mids[mid] = name
                logger.info("Bilibili upuser q=%s mid=%s name=%s", q, mid, name)
                break
    return mids


def _row_int(row: dict, *keys: str) -> int | None:
    for key in keys:
        if key not in row or row[key] is None:
            continue
        try:
            return int(row[key])
        except (TypeError, ValueError):
            continue
    return None


def _row_to_candidate(row: dict, author: str) -> RawCandidate | None:
    settings = get_settings()
    bvid = str(row.get("bvid") or "").strip()
    if not bvid:
        return None
    pubdate = row.get("pubdate") or row.get("pub_time")
    try:
        published = datetime.fromtimestamp(int(pubdate), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None
    max_age_sec = settings.max_content_age_days * 86400
    if (datetime.now(timezone.utc) - published).total_seconds() > max_age_sec:
        return None
    title = _clean_text(str(row.get("title") or ""))
    desc = _clean_text(str(row.get("description") or row.get("desc") or ""))
    author_name = author or _clean_text(str(row.get("author") or ""))
    play = _row_int(row, "play")
    danmaku = _row_int(row, "video_review", "danmaku")
    likes = _row_int(row, "like", "video_favorite")
    favorites = _row_int(row, "favorites", "favorite")
    coins = _row_int(row, "coins", "coin")
    return RawCandidate(
        external_id=f"bilibili:{bvid}",
        source="bilibili",
        url=f"https://www.bilibili.com/video/{bvid}",
        title=title or bvid,
        text=desc,
        author=author_name,
        published_at=published,
        content_kind="social",
        view_count=play,
        like_count=likes,
        danmaku_count=danmaku,
        favorite_count=favorites,
        coin_count=coins,
    )


def fetch_bilibili_candidates(
    keyword: str,
    limit: int = 8,
    expansion: QueryExpansionJSON | None = None,
) -> list[RawCandidate]:
    root_key = f"bilibili:{keyword.lower().strip()}"
    if _throttle(root_key):
        logger.info("Bilibili collector throttled keyword=%s", keyword)
        return []

    search_queries: list[str] = []
    if expansion and expansion.search_queries:
        search_queries.extend(expansion.search_queries)
    if expansion:
        search_queries.extend(expansion.aliases)
    kw = keyword.strip()
    if kw:
        search_queries.append(kw)
    search_queries = list(dict.fromkeys(q for q in search_queries if q.strip()))[:6]

    seen_bv: set[str] = set()
    results: list[RawCandidate] = []
    allowed_mids: dict[str, str] = {}

    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            allowed_mids = _resolve_up_mids(client, keyword, expansion)
            mid_set = set(allowed_mids.keys())

            for q in search_queries:
                if len(results) >= limit:
                    break
                rows = search_videos_wbi(client, q, page_size=max(limit, 20))
                for row in rows:
                    mid = str(row.get("mid") or "")
                    if mid_set:
                        if mid not in mid_set:
                            continue
                        author = allowed_mids.get(mid, _clean_text(str(row.get("author") or "")))
                    else:
                        author = _clean_text(str(row.get("author") or ""))
                        if not _name_matches_expansion(author, expansion, keyword):
                            continue
                    cand = _row_to_candidate(row, author)
                    if cand is None or cand.external_id in seen_bv:
                        continue
                    seen_bv.add(cand.external_id)
                    results.append(cand)
                    if len(results) >= limit:
                        break
    except Exception as exc:  # noqa: BLE001
        logger.warning("Bilibili collector failed keyword=%s: %s", keyword, exc)
        return results

    logger.info(
        "Bilibili keyword=%s matched=%s allowed_mids=%s",
        keyword,
        len(results),
        list(allowed_mids.keys()),
    )
    return results[:limit]
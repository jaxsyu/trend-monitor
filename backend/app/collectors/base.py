from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse, urlunparse


@dataclass
class RawCandidate:
    external_id: str
    source: str
    url: str
    title: str
    text: str
    author: str
    published_at: datetime | None
    content_kind: str = "unknown"
    search_plan: str = ""
    view_count: int | None = None
    like_count: int | None = None
    retweet_count: int | None = None
    reply_count: int | None = None
    danmaku_count: int | None = None
    favorite_count: int | None = None
    coin_count: int | None = None
    is_reply: bool = False
    is_official: bool = False

    def metrics_dict(self) -> dict[str, int]:
        """入库用的互动指标（键名与 Feed API EngagementOut 一致）。"""
        mapping: list[tuple[str, int | None]] = [
            ("views", self.view_count),
            ("likes", self.like_count),
            ("retweets", self.retweet_count),
            ("replies", self.reply_count),
            ("danmaku", self.danmaku_count),
            ("favorites", self.favorite_count),
            ("coins", self.coin_count),
        ]
        out = {k: v for k, v in mapping if v is not None}
        return out

    @staticmethod
    def url_hash(url: str) -> str:
        normalized = normalize_url(url)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:32]


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme or "https", netloc, path, "", parsed.query, ""))


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def keyword_tokens(keyword: str) -> list[str]:
    """用于 RSS 等被动源：全称 + 分段 + 中文昵称后缀（如 程序员鱼皮 → 鱼皮）。"""
    kw = keyword.strip().lower()
    if not kw:
        return []
    tokens: list[str] = [kw]
    for part in re.split(r"[\s,，、/|+]+", kw):
        if len(part) >= 2:
            tokens.append(part)
    if len(kw) >= 4 and _CJK_RE.search(kw):
        if len(kw) >= 2:
            tokens.append(kw[-2:])
        if len(kw) >= 5:
            tokens.append(kw[-3:])
    return list(dict.fromkeys(t for t in tokens if len(t) >= 2))


def source_uses_query_scope(source: str) -> bool:
    """采集时已带关键词的源，无需再做全文子串粗筛。"""
    return source in ("x", "bilibili") or source.startswith("search_")


def terms_match_blob(terms: list[str], *texts: str, author: str = "") -> bool:
    blob = " ".join(t for t in texts if t).lower()
    if author:
        blob = f"{blob} {author.lower()}"
    return any(t.strip().lower() in blob for t in terms if t.strip())


def coarse_match(keyword: str, *texts: str, author: str = "") -> bool:
    return terms_match_blob(keyword_tokens(keyword), *texts, author=author)
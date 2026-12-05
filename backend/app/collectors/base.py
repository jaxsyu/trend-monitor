from __future__ import annotations

import hashlib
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

    @staticmethod
    def url_hash(url: str) -> str:
        normalized = normalize_url(url)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:32]


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme or "https", netloc, path, "", parsed.query, ""))


def coarse_match(keyword: str, *texts: str) -> bool:
    kw = keyword.lower().strip()
    if not kw:
        return False
    blob = " ".join(t for t in texts if t).lower()
    return kw in blob
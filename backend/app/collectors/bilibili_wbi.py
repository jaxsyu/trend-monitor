from __future__ import annotations

import hashlib
import logging
import time
import urllib.parse

import httpx

logger = logging.getLogger(__name__)

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 57, 52, 11, 36,
    6, 34, 63, 20, 44, 62,
]


def _mixin_key(orig: str) -> str:
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB if i < len(orig))


def _enc_wbi(params: dict, img_key: str, sub_key: str) -> dict:
    mixin_key = _mixin_key(img_key + sub_key)
    signed = dict(params)
    signed["wts"] = int(time.time())
    signed = dict(sorted(signed.items()))
    signed = {k: "".join(c for c in str(v) if c not in "!'()*") for k, v in signed.items()}
    query = urllib.parse.urlencode(signed)
    signed["w_rid"] = hashlib.md5((query + mixin_key).encode()).hexdigest()
    return signed


def _get_wbi_keys(client: httpx.Client, headers: dict) -> tuple[str, str] | None:
    try:
        nav = client.get("https://api.bilibili.com/x/web-interface/nav", headers=headers).json()
        wbi = nav.get("data", {}).get("wbi_img") or {}
        img_key = wbi.get("img_url", "").rsplit("/", 1)[-1].split(".")[0]
        sub_key = wbi.get("sub_url", "").rsplit("/", 1)[-1].split(".")[0]
        if img_key and sub_key:
            return img_key, sub_key
    except Exception as exc:  # noqa: BLE001
        logger.warning("Bilibili WBI nav failed: %s", exc)
    return None


def search_videos_wbi(client: httpx.Client, keyword: str, *, page_size: int = 20) -> list[dict]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Referer": "https://search.bilibili.com",
    }
    keys = _get_wbi_keys(client, headers)
    if not keys:
        return []
    img_key, sub_key = keys
    params = _enc_wbi(
        {
            "search_type": "video",
            "keyword": keyword,
            "page": 1,
            "page_size": page_size,
            "order": "pubdate",
        },
        img_key,
        sub_key,
    )
    url = "https://api.bilibili.com/x/web-interface/wbi/search/type?" + urllib.parse.urlencode(params)
    try:
        data = client.get(url, headers=headers).json()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Bilibili WBI search failed keyword=%s: %s", keyword, exc)
        return []
    if data.get("code") != 0:
        logger.warning("Bilibili WBI search code=%s msg=%s", data.get("code"), data.get("message"))
        return []
    result = (data.get("data") or {}).get("result") or []
    return [row for row in result if isinstance(row, dict)]
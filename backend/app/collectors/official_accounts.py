from __future__ import annotations

from functools import lru_cache

import yaml

from app.config import get_settings


@lru_cache
def _load_accounts() -> dict[str, list[str]]:
    settings = get_settings()
    path = settings.official_x_accounts_path
    if not path.exists():
        return {}
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        raw = doc.get("accounts") or {}
        out: dict[str, list[str]] = {}
        for key, handles in raw.items():
            if isinstance(handles, list):
                out[str(key).lower()] = [str(h).strip() for h in handles if str(h).strip()]
        return out
    except Exception:
        return {}


def official_handles_for_keyword(keyword: str) -> list[str]:
    kw = keyword.strip().lower()
    accounts = _load_accounts()
    if kw in accounts:
        return list(accounts[kw])
    # 子串匹配：关键词较短时不启用，避免误伤
    if len(kw) < 3:
        return []
    for name, handles in accounts.items():
        if name in kw or kw in name:
            return list(handles)
    return []


def is_official_handle(author: str) -> bool:
    author_l = author.strip().lower().lstrip("@")
    if not author_l:
        return False
    for handles in _load_accounts().values():
        for h in handles:
            if h.lower().lstrip("@") == author_l:
                return True
    return False
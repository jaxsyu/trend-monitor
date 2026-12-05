from __future__ import annotations

import json
import logging
from functools import lru_cache

from app.config import get_settings
from app.schemas import QueryExpansionJSON
from app.services.deepseek import _chat_json, _read_prompt

logger = logging.getLogger(__name__)


def _fallback_expansion(keyword: str) -> QueryExpansionJSON:
    kw = keyword.strip()
    return QueryExpansionJSON(
        aliases=[kw],
        search_queries=[kw],
        x_handles=[],
        x_search_queries=[kw],
        notes_zh="规则回退扩展（AI 未返回或失败）",
    )


@lru_cache(maxsize=128)
def expand_keyword(keyword: str) -> QueryExpansionJSON:
    kw = keyword.strip()
    if not kw:
        return QueryExpansionJSON()

    settings = get_settings()
    if not settings.deepseek_api_key.strip():
        return _fallback_expansion(kw)

    system = _read_prompt("query_expansion_v1.txt")
    user = json.dumps({"keyword": kw}, ensure_ascii=False)
    payload = _chat_json(system, user)
    if not payload:
        return _fallback_expansion(kw)

    try:
        data = QueryExpansionJSON.model_validate(payload)
    except Exception:  # noqa: BLE001
        logger.warning("Query expansion parse failed keyword=%s", kw)
        return _fallback_expansion(kw)

    aliases = list(dict.fromkeys([kw, *data.aliases]))
    handles = list(dict.fromkeys(data.x_handles))
    bilibili_mids = [str(m).strip() for m in data.bilibili_mids if str(m).strip().isdigit()]
    search_queries = list(dict.fromkeys([kw, *data.search_queries]))[:5]
    x_search_queries = list(
        dict.fromkeys([kw, *data.x_search_queries, *[f"from:{h}" for h in handles[:3]]])
    )[:4]
    return QueryExpansionJSON(
        aliases=aliases,
        search_queries=search_queries,
        x_handles=handles,
        bilibili_mids=bilibili_mids,
        x_search_queries=x_search_queries,
        notes_zh=data.notes_zh,
    )


def clear_expansion_cache() -> None:
    expand_keyword.cache_clear()
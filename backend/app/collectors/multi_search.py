from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.collectors.base import RawCandidate
from app.collectors.search_engines import _should_throttle, _throttle_key, get_engines, rows_to_candidates
from app.collectors.search_plans import plans_for_ids
from app.collectors.url_policy import NEWS, classify_url
from app.config import get_settings

if TYPE_CHECKING:
    from app.schemas import QueryExpansionJSON

logger = logging.getLogger(__name__)


def fetch_multi_search_candidates(
    keyword: str,
    limit_total: int = 12,
    expansion: QueryExpansionJSON | None = None,
) -> list[RawCandidate]:
    settings = get_settings()
    plan_ids = [p.strip() for p in settings.search_plans_enabled.split(",") if p.strip()]
    plans = plans_for_ids(plan_ids)
    engines = get_engines()

    query_strings: list[str] = []
    if expansion and expansion.search_queries:
        query_strings.extend(expansion.search_queries)
    if keyword.strip() not in query_strings:
        query_strings.insert(0, keyword.strip())
    query_strings = list(dict.fromkeys(q for q in query_strings if q.strip()))[:4]

    per_query = max(2, limit_total // max(1, len(query_strings) * max(1, len(plans))))

    seen: set[str] = set()
    results: list[RawCandidate] = []

    for engine in engines:
        for q in query_strings:
            tkey = _throttle_key(engine.name, keyword)
            if _should_throttle(tkey):
                logger.info("Search throttled engine=%s keyword=%s", engine.name, keyword)
                continue
            for plan in plans:
                query = plan.build_query(q)
                rows = engine.search(query, limit=per_query)
                kind = NEWS
                if rows:
                    kind = classify_url(rows[0][1])
                for cand in rows_to_candidates(
                    rows, source=plan.source, plan_id=plan.plan_id, content_kind=kind
                ):
                    if cand.external_id in seen:
                        continue
                    seen.add(cand.external_id)
                    results.append(cand)
                    if len(results) >= limit_total:
                        return results
    return results
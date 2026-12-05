from __future__ import annotations

from dataclasses import dataclass

NEGATIVE_SITES = (
    "-site:baike.baidu.com -site:wikipedia.org -site:wikidata.org "
    "-site:zhihu.com"
)


@dataclass(frozen=True)
class SearchPlan:
    plan_id: str
    source: str
    template: str

    def build_query(self, keyword: str) -> str:
        kw = keyword.strip()
        return self.template.format(kw=kw, neg=NEGATIVE_SITES)


DEFAULT_PLANS: list[SearchPlan] = [
    SearchPlan(
        plan_id="news_general",
        source="search_news",
        template="{kw} {neg}",
    ),
    SearchPlan(
        plan_id="news_en",
        source="search_news",
        template='{kw} (release OR announcement OR launch) news {neg}',
    ),
]


def plans_for_ids(plan_ids: list[str]) -> list[SearchPlan]:
    by_id = {p.plan_id: p for p in DEFAULT_PLANS}
    out: list[SearchPlan] = []
    for pid in plan_ids:
        p = by_id.get(pid.strip())
        if p:
            out.append(p)
    return out or list(DEFAULT_PLANS)
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class WatchCreate(BaseModel):
    keyword: str = Field(min_length=1, max_length=256)


class WatchOut(BaseModel):
    id: int
    keyword: str
    enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class WatchPatch(BaseModel):
    enabled: Optional[bool] = None


class DomainCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    query_scope: str = Field(min_length=1, max_length=512)
    interval_minutes: int = Field(default=120, ge=15, le=24 * 60)


class DomainPatch(BaseModel):
    name: Optional[str] = None
    query_scope: Optional[str] = None
    interval_minutes: Optional[int] = Field(default=None, ge=15, le=24 * 60)
    enabled: Optional[bool] = None


class DomainOut(BaseModel):
    id: int
    name: str
    query_scope: str
    interval_minutes: int
    enabled: bool
    last_run_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class EngagementOut(BaseModel):
    views: Optional[int] = None
    likes: Optional[int] = None
    retweets: Optional[int] = None
    replies: Optional[int] = None
    danmaku: Optional[int] = None
    favorites: Optional[int] = None
    coins: Optional[int] = None


class EnrichedFeedItem(BaseModel):
    id: int
    source: str
    author: str = ""
    url: str
    title: str
    summary_zh: str
    relevance_score: float
    keyword_mentioned: bool = False
    relation_zh: str = ""
    flags: List[str]
    published_at: Optional[datetime]
    fetched_at: Optional[datetime] = None
    engagement: Optional[EngagementOut] = None
    is_official: bool = False
    created_at: datetime
    watch_keyword: Optional[str] = None
    domain_name: Optional[str] = None


class FeedPage(BaseModel):
    items: List[EnrichedFeedItem]
    total: int
    page: int
    page_size: int


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    url: str
    read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationPage(BaseModel):
    items: List[NotificationOut]
    total: int
    page: int
    page_size: int


class DashboardStats(BaseModel):
    feed_total: int
    feed_today: int
    watches_enabled: int
    watches_total: int
    notifications_unread: int


class JobRunOut(BaseModel):
    id: int
    job_type: str
    status: str
    message: str
    meta_json: str
    started_at: datetime
    finished_at: Optional[datetime]

    model_config = {"from_attributes": True}


class HealthOut(BaseModel):
    status: str
    watch_interval_minutes: int
    last_watch_job: Optional[JobRunOut]
    last_domain_job: Optional[JobRunOut]


class JobTriggerRequest(BaseModel):
    job_type: str = Field(default="all", pattern="^(all|watch|domain)$")
    token: Optional[str] = None


class QueryExpansionJSON(BaseModel):
    aliases: List[str] = Field(default_factory=list)
    search_queries: List[str] = Field(default_factory=list)
    x_handles: List[str] = Field(default_factory=list)
    x_search_queries: List[str] = Field(default_factory=list)
    bilibili_mids: List[str] = Field(default_factory=list)
    notes_zh: str = ""

    def all_terms(self, keyword: str) -> List[str]:
        terms = [keyword.strip(), *self.aliases, *self.search_queries]
        out: list[str] = []
        seen: set[str] = set()
        for t in terms:
            k = t.strip().lower()
            if k and k not in seen:
                seen.add(k)
                out.append(k)
        return out


class VerdictJSON(BaseModel):
    is_relevant: bool
    relevance_score: float
    keyword_mentioned: bool = False
    relation_zh: str = ""
    flags: List[str] = Field(default_factory=list)
    summary_zh: str = ""
    reason_zh: str = ""
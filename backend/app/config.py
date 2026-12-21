from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
_PROJECT_ROOT = _BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_PROJECT_ROOT / ".env", _BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    deepseek_api_key: str = ""
    sorsa_api_key: str = ""
    twitterapi_io_api_key: str = ""
    database_url: str = f"sqlite:///{(_PROJECT_ROOT / 'data' / 'trend_monitor.db').resolve()}"
    watch_interval_minutes: int = 30
    domain_default_interval_minutes: int = 120
    job_trigger_token: str = ""
    extra_rss_feeds: str = ""

    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    max_items_per_keyword: int = 15
    relevance_threshold: float = 0.7
    web_search_min_interval_seconds: int = 60

    max_content_age_days: int = 10
    search_engines: str = "duckduckgo,bing"
    search_plans_enabled: str = "news_general,news_en"
    bilibili_search_limit: int = 8
    url_policy_path: Path = _BACKEND_ROOT / "config" / "url_policy.yaml"
    official_x_accounts_path: Path = _BACKEND_ROOT / "config" / "official_x_accounts.yaml"

    x_min_likes: int = 50
    x_min_views: int = 1000
    x_query_suffix: str = "-filter:replies min_faves:50"

    feeds_yaml: Path = _BACKEND_ROOT / "config" / "feeds.yaml"
    prompt_version: str = "v2"


@lru_cache
def get_settings() -> Settings:
    return Settings()

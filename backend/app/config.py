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
    authenticity_threshold: float = 0.6
    web_search_min_interval_seconds: int = 60

    feeds_yaml: Path = _BACKEND_ROOT / "config" / "feeds.yaml"
    prompt_version: str = "v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
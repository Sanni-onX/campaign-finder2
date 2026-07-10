"""Central configuration. Every service reads from this single Settings object.

PaaS-friendly: a bare `postgres://` DATABASE_URL (Railway/Heroku style) is
normalized to the asyncpg driver, the sync URL is derived automatically when
not set, and Celery falls back to Redis as broker/backend when no AMQP URL is
configured - so Railway needs only DATABASE_URL + REDIS_URL.
"""
from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _strip_query_param(url: str, param: str) -> str:
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != param]
    return urlunsplit(parts._replace(query=urlencode(query)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Infrastructure
    database_url: str = "postgresql+asyncpg://campaign:campaign@localhost:5432/campaigns"
    sync_database_url: str = ""  # derived from database_url when unset
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = ""  # falls back to redis_url when unset (Railway)
    celery_result_backend: str = ""  # falls back to redis_url when unset

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_secret_key: str = "dev-secret"
    cors_origins: str = "http://localhost:3000"

    # Crawler
    crawler_user_agents: str = "CampaignIntelBot/1.0 (+https://example.com/bot)"
    crawler_respect_robots: bool = True
    crawler_max_concurrency: int = 16
    crawler_timeout_seconds: int = 25
    crawler_max_retries: int = 3
    crawler_proxy_urls: str = ""
    crawler_render_js_default: bool = False

    # Discovery
    discovery_max_depth: int = 3
    discovery_max_pages_per_domain: int = 500

    # Rule engine thresholds
    rules_discard_below: float = 0.20
    rules_llm_threshold: float = 0.45
    rules_deterministic_threshold: float = 0.75

    # LLM
    llm_provider_order: str = "anthropic,openai,google,local"
    llm_daily_budget_usd: float = 10.0
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-4-8"
    openai_api_key: str = ""
    openai_model: str = "gpt-5"
    google_api_key: str = ""
    google_model: str = "gemini-2.5-pro"
    local_llm_base_url: str = ""
    local_llm_model: str = ""

    # Notifications
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    discord_webhook_url: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "campaigns@example.com"
    notify_webhook_urls: str = ""
    notify_min_quality_score: float = 60.0

    # Observability
    log_level: str = "INFO"
    otel_exporter_otlp_endpoint: str = ""
    prometheus_metrics_enabled: bool = True

    @model_validator(mode="after")
    def _normalize_urls(self) -> "Settings":
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        if "+asyncpg" in url and "sslmode=" in url:
            # asyncpg rejects libpq's sslmode param; Railway private-network
            # URLs don't need it and psycopg (sync URL) keeps its own copy
            url = _strip_query_param(url, "sslmode")
        self.database_url = url

        if not self.sync_database_url:
            self.sync_database_url = self.database_url.replace("+asyncpg", "+psycopg", 1)
        return self

    @property
    def broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def result_backend_url(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def user_agent_list(self) -> list[str]:
        return [ua.strip() for ua in self.crawler_user_agents.split("||") if ua.strip()]

    @property
    def proxy_list(self) -> list[str]:
        return [p.strip() for p in self.crawler_proxy_urls.split(",") if p.strip()]

    @property
    def provider_order(self) -> list[str]:
        return [p.strip() for p in self.llm_provider_order.split(",") if p.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def webhook_url_list(self) -> list[str]:
        return [u.strip() for u in self.notify_webhook_urls.split(",") if u.strip()]

    # Field kept for forward-compat with multiple rotating agents separated by "||"
    ua_rotation: list[str] = Field(default_factory=list, exclude=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()

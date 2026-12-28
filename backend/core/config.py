"""Environment-based configuration."""

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MPS_", env_file=".env", extra="ignore")

    environment: str = "development"
    log_level: str = "INFO"
    log_json: bool = True

    database_url: str = "postgresql+asyncpg://mpscanner:mpscanner@localhost:5432/mpscanner"
    valkey_url: str = "valkey://localhost:6379/0"
    queue_prefix: str = "mps"

    # Authentication (JWT in an HttpOnly cookie for the web, Bearer header for Android).
    auth_secret_key: str = DEV_SECRET
    auth_token_ttl_seconds: int = 7 * 24 * 3600
    auth_cookie_name: str = "mps_session"
    auth_cookie_secure: bool = False
    auth_max_failed_logins: int = 10
    auth_failed_login_window_seconds: int = 900

    # Connectors registered in code are only exposed when enabled here.
    enable_mock_connector: bool = True

    # Scheduler
    scheduler_tick_seconds: float = 2.0
    scheduler_batch_size: int = 100
    min_interval_seconds: int = 60
    stale_queued_seconds: int = 120
    running_grace_seconds: int = 60

    # Worker / jobs
    default_job_timeout_seconds: int = 120
    default_max_attempts: int = 3
    retry_base_seconds: float = 5.0
    retry_max_seconds: float = 300.0
    concurrency_lease_seconds: int = 600
    concurrency_retry_seconds: float = 3.0
    cancel_poll_seconds: float = 1.0
    worker_concurrency: int = Field(default=4, ge=1)
    worker_shutdown_grace_seconds: float = 30.0
    cancel_key_ttl_seconds: int = 86400

    # Push notifications (FCM HTTP v1). Disabled when no service account file is configured.
    fcm_credentials_file: str | None = None
    fcm_endpoint: str = "https://fcm.googleapis.com"
    push_interval_seconds: float = 2.0
    push_batch_size: int = Field(default=20, ge=1)
    push_max_attempts: int = Field(default=5, ge=1)
    push_max_age_seconds: int = 3600
    push_timeout_seconds: float = 10.0

    # Marketplace connectors (Phase 4).
    # Browser worker: path to a Chromium binary; empty = the one installed by `playwright install`.
    browser_executable_path: str | None = None
    browser_headless: bool = True
    # Default User-Agent of HTTP connectors; a connector's `config.user_agent` overrides it.
    connector_user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )

    # Telegram delivery (Phase 5). Without a bot token Telegram is disabled.
    telegram_bot_token: str | None = None
    telegram_api_base: str = "https://api.telegram.org"
    telegram_interval_seconds: float = 3.0
    telegram_batch_size: int = Field(default=20, ge=1)
    telegram_max_attempts: int = Field(default=5, ge=1)
    telegram_max_age_seconds: int = 3600
    telegram_timeout_seconds: float = 10.0

    # AI keyword expansion via the Claude API (Phase 5). Without a key the feature is hidden.
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-6"
    anthropic_effort: str = "low"
    anthropic_timeout_seconds: float = 60.0

    api_default_page_size: int = Field(default=20, ge=1)
    api_max_page_size: int = Field(default=100, ge=1)

    @model_validator(mode="after")
    def _require_secret_in_production(self) -> "Settings":
        if self.environment == "production" and (
            self.auth_secret_key == DEV_SECRET or len(self.auth_secret_key) < 32
        ):
            raise ValueError("MPS_AUTH_SECRET_KEY must be set (32+ characters) in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

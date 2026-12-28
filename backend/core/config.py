"""Environment-based configuration."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MPS_", env_file=".env", extra="ignore")

    environment: str = "development"
    log_level: str = "INFO"
    log_json: bool = True

    database_url: str = "postgresql+asyncpg://mpscanner:mpscanner@localhost:5432/mpscanner"
    valkey_url: str = "valkey://localhost:6379/0"
    queue_prefix: str = "mps"

    # Phase 1 has no authentication (that is Phase 2). Every request acts as this user.
    default_user_email: str = "owner@mp-scanner.local"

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

    api_default_page_size: int = Field(default=20, ge=1)
    api_max_page_size: int = Field(default=100, ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()

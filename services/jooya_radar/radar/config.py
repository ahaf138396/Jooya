"""Application configuration using Pydantic settings."""

from __future__ import annotations

from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    radar_database_url: Optional[str] = Field(default=None, alias="RADAR_DATABASE_URL")
    database_url: Optional[str] = Field(default=None, alias="DATABASE_URL")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    radar_scheduler_interval_seconds: int = Field(default=60, alias="RADAR_SCHEDULER_INTERVAL_SECONDS")
    radar_max_seeds_per_source_per_run: int = Field(default=50, alias="RADAR_MAX_SEEDS_PER_SOURCE_PER_RUN")
    radar_max_recrawl_per_source_per_run: int = Field(default=100, alias="RADAR_MAX_RECRAWL_PER_SOURCE_PER_RUN")
    radar_max_frontier_per_source: int = Field(default=5000, alias="RADAR_MAX_FRONTIER_PER_SOURCE")
    radar_scheduler_global_limit_per_run: int = Field(default=2000, alias="RADAR_SCHEDULER_GLOBAL_LIMIT_PER_RUN")
    radar_discovery_refresh_interval_seconds: int = Field(default=1800, alias="RADAR_DISCOVERY_REFRESH_INTERVAL_SECONDS")
    radar_worker_concurrency_hint: int = Field(default=1, alias="RADAR_WORKER_CONCURRENCY_HINT")
    radar_robots_refresh_interval_seconds: int = Field(default=3600, alias="RADAR_ROBOTS_REFRESH_INTERVAL_SECONDS")
    radar_stats_refresh_interval_seconds: int = Field(default=900, alias="RADAR_STATS_REFRESH_INTERVAL_SECONDS")

    joya_bot_user_agent: str = Field(default="JooyaBot/1.0", alias="JOYA_BOT_USER_AGENT")

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def resolved_database_url(self) -> str:
        dsn = self.radar_database_url or self.database_url
        if not dsn:
            raise ValueError("DATABASE_URL or RADAR_DATABASE_URL must be set")
        return normalize_database_url(dsn)


def normalize_database_url(dsn: str) -> str:
    """Normalize DSN variants to SQLAlchemy-compatible URLs."""
    if dsn.startswith("postgres://"):
        return "postgresql://" + dsn[len("postgres://") :]
    return dsn


def get_settings() -> Settings:
    """Return application settings instance."""
    return Settings()

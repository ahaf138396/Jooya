"""Application configuration using Pydantic settings."""

from __future__ import annotations

import json
from typing import Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    radar_database_url: Optional[str] = Field(default=None, alias="RADAR_DATABASE_URL")
    database_url: Optional[str] = Field(default=None, alias="DATABASE_URL")
    radar_auto_bootstrap_schema: bool = Field(default=False, alias="RADAR_AUTO_BOOTSTRAP_SCHEMA")
    radar_initial_admin_password: Optional[str] = Field(default=None, alias="RADAR_INITIAL_ADMIN_PASSWORD")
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
    radar_frontier_retention_days: int = Field(default=30, alias="RADAR_FRONTIER_RETENTION_DAYS")
    radar_frontier_terminal_statuses: str = Field(
        default="DONE,FAILED,SKIPPED_ROBOTS",
        alias="RADAR_FRONTIER_TERMINAL_STATUSES",
    )
    radar_stats_retention_days: int = Field(default=365, alias="RADAR_STATS_RETENTION_DAYS")
    radar_api_error_events_retention_days: int = Field(default=30, alias="RADAR_API_ERROR_EVENTS_RETENTION_DAYS")
    radar_maintenance_interval_seconds: int = Field(default=3600, alias="RADAR_MAINTENANCE_INTERVAL_SECONDS")
    robots_fetch_failure_policy: str = Field(default="permissive", alias="ROBOTS_FETCH_FAILURE_POLICY")

    joya_bot_user_agent: str = Field(default="JooyaBot/1.0", alias="JOYA_BOT_USER_AGENT")
    env: str = Field(default="dev", alias="ENV")
    cors_allow_origins: str = Field(default="", alias="CORS_ALLOW_ORIGINS")
    cors_allow_credentials: bool = Field(default=True, alias="CORS_ALLOW_CREDENTIALS")
    jwt_secret_key: str = Field(default="change-me", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_access_ttl_minutes: int = Field(default=15, alias="JWT_ACCESS_TTL_MINUTES")
    jwt_refresh_ttl_days: int = Field(default=30, alias="JWT_REFRESH_TTL_DAYS")
    jwt_issuer: str = Field(default="jooya-radar", alias="JWT_ISSUER")
    jwt_audience: str = Field(default="jooya-radar-api", alias="JWT_AUDIENCE")
    jwt_refresh_rotation_enabled: bool = Field(default=True, alias="JWT_REFRESH_ROTATION_ENABLED")
    jwt_refresh_reuse_grace_seconds: int = Field(default=0, alias="JWT_REFRESH_REUSE_GRACE_SECONDS")
    jwt_refresh_revoke_all_on_reuse: bool = Field(default=True, alias="JWT_REFRESH_REVOKE_ALL_ON_REUSE")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")
    rate_limit_max_requests: int = Field(default=120, alias="RATE_LIMIT_MAX_REQUESTS")
    rate_limit_backend: str = Field(default="memory", alias="RATE_LIMIT_BACKEND")
    redis_url: Optional[str] = Field(default=None, alias="REDIS_URL")
    auth_exempt_paths: str = Field(
        default="healthz,auth/login,auth/refresh,auth/logout,/contracts/api/v1/openapi.json",
        alias="AUTH_EXEMPT_PATHS",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )


    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        """Fail fast on unsafe production configuration.

        Development keeps permissive defaults, but production-like environments
        must not start with placeholder secrets or process-local controls that
        break under horizontal scaling.
        """
        if self.env.lower() not in {"prod", "production", "stage", "staging"}:
            return self

        weak_jwt_values = {"", "change-me", "changeme", "secret", "admin", "password"}
        if self.jwt_secret_key.strip().lower() in weak_jwt_values or len(self.jwt_secret_key.strip()) < 32:
            raise ValueError(
                "Unsafe JWT_SECRET_KEY for production: provide a high-entropy secret "
                "from a secret manager or protected environment variable."
            )

        if self.rate_limit_backend.strip().lower() != "redis":
            raise ValueError(
                "RATE_LIMIT_BACKEND=redis is required in production so rate limits "
                "are enforced across all API replicas."
            )
        if not self.redis_url:
            raise ValueError("REDIS_URL is required when RATE_LIMIT_BACKEND=redis in production.")
        return self

    @property
    def resolved_database_url(self) -> str:
        dsn = self.radar_database_url or self.database_url
        if not dsn:
            raise ValueError("DATABASE_URL or RADAR_DATABASE_URL must be set")
        return normalize_database_url(dsn)

    @property
    def resolved_cors_allow_origins(self) -> list[str]:
        if self.cors_allow_origins:
            stripped = self.cors_allow_origins.strip()
            if stripped.startswith("["):
                return [origin.strip() for origin in json.loads(stripped) if origin.strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]

        if self.env.lower() in {"dev", "development", "local"}:
            return [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:4173",
                "http://127.0.0.1:4173",
                "http://localhost:3000",
                "http://127.0.0.1:3000",
            ]
        return []

    @property
    def resolved_radar_frontier_terminal_statuses(self) -> list[str]:
        stripped = self.radar_frontier_terminal_statuses.strip()
        if not stripped:
            return ["DONE", "FAILED", "SKIPPED_ROBOTS"]
        return [token.strip().upper() for token in stripped.split(",") if token.strip()]

    @property
    def resolved_auth_exempt_paths(self) -> list[str]:
        """Return public paths exempt from the default Radar API auth gate.

        Entries can be absolute paths (``/api/radar/v1/healthz`` or
        ``/contracts/api/v1/openapi.json``), paths relative to the Radar API
        prefix (``healthz``), or prefix globs ending in ``/**``.
        """
        stripped = self.auth_exempt_paths.strip()
        if not stripped:
            return []
        paths: list[str] = []
        for raw_path in stripped.split(","):
            path = raw_path.strip()
            if not path:
                continue
            if not path.startswith("/"):
                path = "/api/radar/v1/" + path.lstrip("/")
            paths.append(path.rstrip("/") if path != "/" else path)
        return paths


def normalize_database_url(dsn: str) -> str:
    """Normalize DSN variants to SQLAlchemy-compatible URLs."""
    if dsn.startswith("postgres://"):
        return "postgresql://" + dsn[len("postgres://") :]
    return dsn


def get_settings() -> Settings:
    """Return application settings instance."""
    return Settings()

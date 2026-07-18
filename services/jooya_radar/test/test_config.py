import pytest

from radar.config import Settings, normalize_database_url


def test_resolved_database_url_prefers_radar_database_url(monkeypatch):
    monkeypatch.setenv("RADAR_DATABASE_URL", "postgres://radar:radar@db:5432/jooya")
    monkeypatch.setenv("DATABASE_URL", "postgresql://fallback:fallback@db:5432/other")

    settings = Settings()

    assert settings.resolved_database_url == "postgresql://radar:radar@db:5432/jooya"


def test_resolved_database_url_falls_back_to_database_url(monkeypatch):
    monkeypatch.delenv("RADAR_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")

    settings = Settings()

    assert settings.resolved_database_url == "sqlite+pysqlite:///:memory:"


def test_resolved_database_url_requires_one_env(monkeypatch):
    monkeypatch.delenv("RADAR_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    settings = Settings(database_url=None, radar_database_url=None)

    with pytest.raises(ValueError):
        _ = settings.resolved_database_url


def test_normalize_database_url_converts_postgres_scheme():
    assert normalize_database_url("postgres://u:p@localhost:5432/db") == "postgresql://u:p@localhost:5432/db"
    assert normalize_database_url("postgresql://u:p@localhost:5432/db") == "postgresql://u:p@localhost:5432/db"


def test_cors_allow_origins_supports_csv_env(monkeypatch):
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "https://ui.example.com, https://admin.example.com")

    settings = Settings()

    assert settings.resolved_cors_allow_origins == ["https://ui.example.com", "https://admin.example.com"]


def test_cors_allow_origins_dev_default(monkeypatch):
    monkeypatch.delenv("CORS_ALLOW_ORIGINS", raising=False)
    monkeypatch.setenv("ENV", "dev")

    settings = Settings()

    assert settings.resolved_cors_allow_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def test_robots_fetch_failure_policy_config(monkeypatch):
    monkeypatch.setenv("ROBOTS_FETCH_FAILURE_POLICY", "strict")

    settings = Settings()

    assert settings.robots_fetch_failure_policy == "strict"


def test_jwt_auth_and_rotation_settings(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "unit-test-secret")
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TTL_MINUTES", "10")
    monkeypatch.setenv("JWT_REFRESH_TTL_DAYS", "14")
    monkeypatch.setenv("JWT_ISSUER", "issuer")
    monkeypatch.setenv("JWT_AUDIENCE", "audience")
    monkeypatch.setenv("JWT_REFRESH_ROTATION_ENABLED", "true")
    monkeypatch.setenv("JWT_REFRESH_REUSE_GRACE_SECONDS", "5")
    monkeypatch.setenv("JWT_REFRESH_REVOKE_ALL_ON_REUSE", "true")

    settings = Settings()

    assert settings.jwt_secret_key == "unit-test-secret"
    assert settings.jwt_algorithm == "HS256"
    assert settings.jwt_access_ttl_minutes == 10
    assert settings.jwt_refresh_ttl_days == 14
    assert settings.jwt_issuer == "issuer"
    assert settings.jwt_audience == "audience"
    assert settings.jwt_refresh_rotation_enabled is True
    assert settings.jwt_refresh_reuse_grace_seconds == 5
    assert settings.jwt_refresh_revoke_all_on_reuse is True


def test_auth_exempt_paths_support_relative_absolute_and_glob_entries():
    settings = Settings(auth_exempt_paths="healthz,/contracts/api/v1/openapi.json,debug/public/**")

    assert settings.resolved_auth_exempt_paths == [
        "/api/radar/v1/healthz",
        "/contracts/api/v1/openapi.json",
        "/api/radar/v1/debug/public/**",
    ]


def test_production_rejects_placeholder_jwt_secret(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me")
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "redis")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")

    with pytest.raises(ValueError, match="Unsafe JWT_SECRET_KEY"):
        Settings()


def test_production_requires_distributed_rate_limiter(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 48)
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "memory")

    with pytest.raises(ValueError, match="RATE_LIMIT_BACKEND=redis"):
        Settings()


def test_production_accepts_secret_manager_and_redis_config(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 48)
    monkeypatch.setenv("RATE_LIMIT_BACKEND", "redis")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")

    settings = Settings()

    assert settings.rate_limit_backend == "redis"
    assert settings.redis_url == "redis://redis:6379/0"

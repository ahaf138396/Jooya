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

import asyncio
from unittest.mock import AsyncMock

import pytest

from crawler.storage.postgres import postgres_init


def test_init_postgres_uses_postgres_components_when_url_missing(monkeypatch):
    monkeypatch.setattr(postgres_init, "load_environment", lambda: None)
    monkeypatch.delenv("RADAR_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_USER", "crawler")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_DB", "crawler_db")

    init_mock = AsyncMock()
    generate_mock = AsyncMock()
    ensure_columns_mock = AsyncMock()
    monkeypatch.setattr(postgres_init.Tortoise, "init", init_mock)
    monkeypatch.setattr(postgres_init.Tortoise, "generate_schemas", generate_mock)
    monkeypatch.setattr(postgres_init, "_ensure_page_metadata_columns", ensure_columns_mock)

    asyncio.run(postgres_init.init_postgres())

    init_mock.assert_awaited_once()
    ensure_columns_mock.assert_awaited_once()
    kwargs = init_mock.await_args.kwargs
    assert kwargs["db_url"] == "asyncpg://crawler:secret@db:5433/crawler_db"


def test_init_postgres_raises_when_no_database_config(monkeypatch):
    monkeypatch.setattr(postgres_init, "load_environment", lambda: None)
    for key in [
        "RADAR_DATABASE_URL",
        "DATABASE_URL",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
    ]:
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(RuntimeError, match="Database configuration is missing"):
        asyncio.run(postgres_init.init_postgres())


def test_ensure_page_metadata_columns_executes_additive_alters(monkeypatch):
    execute_mock = AsyncMock()

    class _Conn:
        execute_script = execute_mock

    monkeypatch.setattr(postgres_init.Tortoise, "get_connection", lambda _name: _Conn())

    asyncio.run(postgres_init._ensure_page_metadata_columns())

    scripts = [call.args[0] for call in execute_mock.await_args_list]
    assert len(scripts) == 4
    assert any("ALTER TABLE IF EXISTS page_metadata" in script for script in scripts)
    assert any("ALTER TABLE IF EXISTS page_metadata_analytics" in script for script in scripts)
    assert any("ADD COLUMN IF NOT EXISTS language_confidence" in script for script in scripts)
    assert any("ADD COLUMN IF NOT EXISTS spam_score" in script for script in scripts)
    assert any("ADD COLUMN IF NOT EXISTS spam_flags" in script for script in scripts)
    assert any("CREATE TABLE IF NOT EXISTS page_metadata_analytics" in script for script in scripts)
    assert any("INSERT INTO page_metadata_analytics" in script for script in scripts)


def test_init_postgres_rejects_auto_schema_in_production(monkeypatch):
    monkeypatch.setattr(postgres_init, "load_environment", lambda: None)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("CRAWLER_AUTO_INIT_SCHEMA", "true")
    monkeypatch.setenv("DATABASE_URL", "postgresql://crawler:secret@db:5432/crawler_db")
    monkeypatch.setattr(postgres_init.Tortoise, "init", AsyncMock())

    with pytest.raises(RuntimeError, match="CRAWLER_AUTO_INIT_SCHEMA must be disabled"):
        asyncio.run(postgres_init.init_postgres())

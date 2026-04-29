import os
from loguru import logger
from tortoise import Tortoise

from crawler.utils.db_utils import to_asyncpg_dsn
from crawler.utils.env_loader import load_environment


async def _ensure_page_metadata_columns() -> None:
    """
    Backfill additive columns that may be missing on existing deployments.

    `generate_schemas(safe=True)` does not alter existing tables, but it does try
    to create indexes declared in models. If a newly indexed column is missing in
    an older database, schema generation crashes with UndefinedColumnError.
    """
    # Keep this list additive-only and idempotent.
    column_defs: tuple[tuple[str, str], ...] = (
        ("language_confidence", "DOUBLE PRECISION"),
        ("language_token_purity", "DOUBLE PRECISION"),
        ("language_script_consistency", "DOUBLE PRECISION"),
        ("language_gate_triggered", "BOOLEAN NOT NULL DEFAULT FALSE"),
        ("spam_score", "DOUBLE PRECISION"),
        ("spam_flags", "JSONB"),
        ("spam_gate_triggered", "BOOLEAN NOT NULL DEFAULT FALSE"),
    )

    for column_name, sql_type in column_defs:
        await Tortoise.get_connection("default").execute_script(
            f"""
            ALTER TABLE IF EXISTS page_metadata
            ADD COLUMN IF NOT EXISTS {column_name} {sql_type};
            """
        )


async def init_postgres() -> None:
    """
    اتصال به PostgreSQL و ساخت/بررسی جداول.
    """
    load_environment()
    # Radar uses `DATABASE_URL` (e.g. postgresql+psycopg2://...). Support it
    # alongside the legacy POSTGRES_* environment variables used previously in
    # the crawler so that both services can share the same database.
    url = os.getenv("RADAR_DATABASE_URL")
    source = "RADAR_DATABASE_URL"

    if not url:
        url = os.getenv("DATABASE_URL")
        source = "DATABASE_URL"

    if not url:
        pg_user = os.getenv("POSTGRES_USER")
        pg_password = os.getenv("POSTGRES_PASSWORD")
        pg_host = os.getenv("POSTGRES_HOST")
        pg_port = os.getenv("POSTGRES_PORT") or "5432"
        pg_db = os.getenv("POSTGRES_DB")
        if all([pg_user, pg_password, pg_host, pg_db]):
            url = f"postgresql://{pg_user}:{pg_password}@{pg_host}:{pg_port}/{pg_db}"
            source = "POSTGRES_*"

    db_url = to_asyncpg_dsn(url)
    if not db_url:
        raise RuntimeError(
            "Database configuration is missing. Set RADAR_DATABASE_URL or DATABASE_URL, "
            "or define POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB."
        )

    logger.info("Initializing PostgreSQL and ORM models (urls_frontier is queue source of truth, config source: {}).", source)

    await Tortoise.init(
        db_url=db_url,
        modules={
            "models": [
                "crawler.storage.models.page_model",
                "crawler.storage.models.outbound_link_model",
                "crawler.storage.models.page_decision_model",
                "crawler.storage.models.page_metadata_model",
                "crawler.storage.models.crawl_error_log_model",
                "crawler.storage.models.domain_crawl_policy_model",
            ]
        },
    )

    await _ensure_page_metadata_columns()
    await Tortoise.generate_schemas(safe=True)
    logger.info("PostgreSQL tables created or verified.")

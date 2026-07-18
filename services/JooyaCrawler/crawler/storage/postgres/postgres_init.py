import os
from loguru import logger
from tortoise import Tortoise

from crawler.utils.db_utils import to_asyncpg_dsn
from crawler.utils.env_loader import load_environment


async def _ensure_page_metadata_compatibility_schema() -> None:
    """
    Prepare legacy crawler schemas for the split PageMetadata layout.

    `generate_schemas(safe=True)` creates missing tables, but it does not alter
    existing tables. These idempotent statements keep older deployments online
    during the compatibility window by:
    - ensuring all lean-core columns exist before model index creation;
    - creating the analytics table when Alembic has not run yet;
    - backfilling analytics from the legacy wide `page_metadata` columns;
    - intentionally leaving legacy wide columns in place for rollback readers.
    """
    conn = Tortoise.get_connection("default")

    await conn.execute_script(
        """
        ALTER TABLE IF EXISTS page_metadata
            ADD COLUMN IF NOT EXISTS canonical_url VARCHAR(2048),
            ADD COLUMN IF NOT EXISTS extractor_version VARCHAR(32),
            ADD COLUMN IF NOT EXISTS hash_text VARCHAR(64),
            ADD COLUMN IF NOT EXISTS hash_html VARCHAR(64),
            ADD COLUMN IF NOT EXISTS near_dup_fingerprint VARCHAR(16),
            ADD COLUMN IF NOT EXISTS page_domain VARCHAR(255),
            ADD COLUMN IF NOT EXISTS source_id INTEGER,
            ADD COLUMN IF NOT EXISTS is_feed BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS is_feed_hint_by_url BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS is_feed_detected_by_content BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS document_kind_detected VARCHAR(32),
            ADD COLUMN IF NOT EXISTS is_feed_or_category BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS skip_indexing BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS is_exact_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS is_near_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS duplicate_of_page_id INTEGER,
            ADD COLUMN IF NOT EXISTS html_length INTEGER,
            ADD COLUMN IF NOT EXISTS text_length INTEGER,
            ADD COLUMN IF NOT EXISTS link_count INTEGER NOT NULL DEFAULT 0,
            ADD COLUMN IF NOT EXISTS language VARCHAR(16),
            ADD COLUMN IF NOT EXISTS keywords JSONB,
            ADD COLUMN IF NOT EXISTS content_score INTEGER,
            ADD COLUMN IF NOT EXISTS content_quality VARCHAR(8),
            ADD COLUMN IF NOT EXISTS quality_confidence DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS extraction_method VARCHAR(64),
            ADD COLUMN IF NOT EXISTS word_count INTEGER,
            ADD COLUMN IF NOT EXISTS longest_block INTEGER,
            ADD COLUMN IF NOT EXISTS link_density DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS short_word_ratio DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS repetition_penalty DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS unique_word_ratio DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS unique_word_ratio_norm DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS unique_word_ratio_raw DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS boilerplate_ratio DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS near_dup_score DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_confidence DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_token_purity DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_script_consistency DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS spam_score DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS spam_flags JSONB,
            ADD COLUMN IF NOT EXISTS spam_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE;
        """
    )

    await conn.execute_script(
        """
        DO $$
        BEGIN
            IF to_regclass('public.page_metadata') IS NOT NULL THEN
                CREATE TABLE IF NOT EXISTS page_metadata_analytics (
                    id SERIAL PRIMARY KEY,
                    metadata_id INTEGER NOT NULL UNIQUE REFERENCES page_metadata(id) ON DELETE CASCADE,
                    html_length INTEGER,
                    text_length INTEGER,
                    link_count INTEGER NOT NULL DEFAULT 0,
                    language VARCHAR(16),
                    keywords JSONB,
                    content_score INTEGER,
                    content_quality VARCHAR(8),
                    quality_confidence DOUBLE PRECISION,
                    extraction_method VARCHAR(64),
                    word_count INTEGER,
                    longest_block INTEGER,
                    link_density DOUBLE PRECISION,
                    short_word_ratio DOUBLE PRECISION,
                    repetition_penalty DOUBLE PRECISION,
                    unique_word_ratio DOUBLE PRECISION,
                    unique_word_ratio_norm DOUBLE PRECISION,
                    unique_word_ratio_raw DOUBLE PRECISION,
                    boilerplate_ratio DOUBLE PRECISION,
                    near_dup_score DOUBLE PRECISION,
                    language_confidence DOUBLE PRECISION,
                    language_token_purity DOUBLE PRECISION,
                    language_script_consistency DOUBLE PRECISION,
                    language_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE,
                    spam_score DOUBLE PRECISION,
                    spam_flags JSONB,
                    spam_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE
                );
            END IF;
        END $$;
        """
    )

    await conn.execute_script(
        """
        ALTER TABLE IF EXISTS page_metadata_analytics
            ADD COLUMN IF NOT EXISTS html_length INTEGER,
            ADD COLUMN IF NOT EXISTS text_length INTEGER,
            ADD COLUMN IF NOT EXISTS link_count INTEGER NOT NULL DEFAULT 0,
            ADD COLUMN IF NOT EXISTS language VARCHAR(16),
            ADD COLUMN IF NOT EXISTS keywords JSONB,
            ADD COLUMN IF NOT EXISTS content_score INTEGER,
            ADD COLUMN IF NOT EXISTS content_quality VARCHAR(8),
            ADD COLUMN IF NOT EXISTS quality_confidence DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS extraction_method VARCHAR(64),
            ADD COLUMN IF NOT EXISTS word_count INTEGER,
            ADD COLUMN IF NOT EXISTS longest_block INTEGER,
            ADD COLUMN IF NOT EXISTS link_density DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS short_word_ratio DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS repetition_penalty DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS unique_word_ratio DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS unique_word_ratio_norm DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS unique_word_ratio_raw DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS boilerplate_ratio DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS near_dup_score DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_confidence DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_token_purity DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_script_consistency DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS language_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS spam_score DOUBLE PRECISION,
            ADD COLUMN IF NOT EXISTS spam_flags JSONB,
            ADD COLUMN IF NOT EXISTS spam_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE;
        """
    )

    await conn.execute_script(
        """
        DO $$
        BEGIN
            IF to_regclass('public.page_metadata') IS NOT NULL
               AND to_regclass('public.page_metadata_analytics') IS NOT NULL THEN
                INSERT INTO page_metadata_analytics (
                    metadata_id,
                    html_length,
                    text_length,
                    link_count,
                    language,
                    keywords,
                    content_score,
                    content_quality,
                    quality_confidence,
                    extraction_method,
                    word_count,
                    longest_block,
                    link_density,
                    short_word_ratio,
                    repetition_penalty,
                    unique_word_ratio,
                    unique_word_ratio_norm,
                    unique_word_ratio_raw,
                    boilerplate_ratio,
                    near_dup_score,
                    language_confidence,
                    language_token_purity,
                    language_script_consistency,
                    language_gate_triggered,
                    spam_score,
                    spam_flags,
                    spam_gate_triggered
                )
                SELECT
                    pm.id,
                    pm.html_length,
                    pm.text_length,
                    COALESCE(pm.link_count, 0),
                    pm.language,
                    pm.keywords,
                    pm.content_score,
                    pm.content_quality,
                    pm.quality_confidence,
                    pm.extraction_method,
                    pm.word_count,
                    pm.longest_block,
                    pm.link_density,
                    pm.short_word_ratio,
                    pm.repetition_penalty,
                    pm.unique_word_ratio,
                    pm.unique_word_ratio_norm,
                    pm.unique_word_ratio_raw,
                    pm.boilerplate_ratio,
                    pm.near_dup_score,
                    pm.language_confidence,
                    pm.language_token_purity,
                    pm.language_script_consistency,
                    COALESCE(pm.language_gate_triggered, FALSE),
                    pm.spam_score,
                    pm.spam_flags,
                    COALESCE(pm.spam_gate_triggered, FALSE)
                FROM page_metadata pm
                WHERE to_regclass('public.page_metadata') IS NOT NULL
                ON CONFLICT (metadata_id) DO NOTHING;

            END IF;
        END $$;
        """
    )


# Backward-compatible name retained for older tests/imports.
_ensure_page_metadata_columns = _ensure_page_metadata_compatibility_schema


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

    auto_schema = os.getenv("CRAWLER_AUTO_INIT_SCHEMA", "true").strip().lower() in {"1", "true", "yes", "on"}
    production_like = os.getenv("ENV", "dev").strip().lower() in {"prod", "production", "stage", "staging"}
    if production_like and auto_schema:
        raise RuntimeError(
            "CRAWLER_AUTO_INIT_SCHEMA must be disabled in production. "
            "Run Radar Alembic migrations as the single database schema authority before starting crawler workers."
        )

    if auto_schema:
        await _ensure_page_metadata_columns()
        await Tortoise.generate_schemas(safe=True)
        logger.info("PostgreSQL tables created or verified by crawler compatibility auto-init.")
    else:
        logger.info("Crawler schema auto-init disabled; relying on Alembic-managed database schema.")

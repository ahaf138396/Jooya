"""Split page metadata analytics into a one-to-one table.

Revision ID: 20260530_120000
Revises: 20260518_130000
Create Date: 2026-05-30 12:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20260530_120000"
down_revision = "20260518_130000"
branch_labels = None
depends_on = None


ANALYTICS_COLUMNS = (
    "html_length",
    "text_length",
    "link_count",
    "language",
    "keywords",
    "content_score",
    "content_quality",
    "quality_confidence",
    "extraction_method",
    "word_count",
    "longest_block",
    "link_density",
    "short_word_ratio",
    "repetition_penalty",
    "unique_word_ratio",
    "unique_word_ratio_norm",
    "unique_word_ratio_raw",
    "boilerplate_ratio",
    "near_dup_score",
    "language_confidence",
    "language_token_purity",
    "language_script_consistency",
    "language_gate_triggered",
    "spam_score",
    "spam_flags",
    "spam_gate_triggered",
)


def upgrade() -> None:
    op.execute(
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
            ADD COLUMN IF NOT EXISTS spam_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE
        """
    )

    op.execute(
        """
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
        )
        """
    )

    op.execute(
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
            ADD COLUMN IF NOT EXISTS spam_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE
        """
    )

    op.execute(
        f"""
        INSERT INTO page_metadata_analytics (metadata_id, {", ".join(ANALYTICS_COLUMNS)})
        SELECT
            id,
            html_length,
            text_length,
            COALESCE(link_count, 0),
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
            COALESCE(language_gate_triggered, FALSE),
            spam_score,
            spam_flags,
            COALESCE(spam_gate_triggered, FALSE)
        FROM page_metadata
        ON CONFLICT (metadata_id) DO NOTHING
        """
    )

    # Query-path indexes stay on the lean core table. Analytical columns are not
    # broadly indexed during the compatibility window.
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_page_metadata_domain_source_hash_text
        ON page_metadata (page_domain, source_id, hash_text)
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_page_metadata_domain_source_near_dup
        ON page_metadata (page_domain, source_id, near_dup_fingerprint)
        """
    )

    # Drop redundant/analytics-focused legacy indexes. The columns remain on
    # page_metadata for rollback readers until a later cleanup migration.
    for index_name in (
        "idx_page_metada_content_aff1c3",
        "idx_page_metadata_content_quality",
        "idx_page_metada_languag_d50462",
        "idx_page_metadata_language",
        "idx_page_metada_extract_e30ffc",
        "idx_page_metada_canonic_c4005e",
        "page_metadata_canonical_url_idx",
        "idx_page_metada_is_feed_3f962e",
        "idx_page_metada_is_feed_b20d83",
        "idx_page_metadata_is_feed",
    ):
        op.execute(sa.text(f'DROP INDEX IF EXISTS {index_name}'))


def downgrade() -> None:
    for index_name in (
        "idx_page_metadata_domain_source_near_dup",
        "idx_page_metadata_domain_source_hash_text",
    ):
        op.execute(sa.text(f'DROP INDEX IF EXISTS {index_name}'))

    op.drop_table("page_metadata_analytics")

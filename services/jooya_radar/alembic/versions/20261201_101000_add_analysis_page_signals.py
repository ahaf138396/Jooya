"""Store page signals used by deterministic Analysis Run scoring.

Revision ID: 20261201_101000
Revises: 20261201_090000
Create Date: 2026-12-01 10:10:00
"""
from alembic import op
import sqlalchemy as sa

revision = "20261201_101000"
down_revision = "20261201_090000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("analysis_pages", sa.Column("html_lang", sa.String(length=32), nullable=True))
    op.add_column("analysis_pages", sa.Column("canonical_url", sa.String(length=2048), nullable=True))
    op.add_column("analysis_pages", sa.Column("meta_robots", sa.String(length=255), nullable=True))
    op.add_column("analysis_pages", sa.Column("h1_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("analysis_pages", sa.Column("word_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("analysis_pages", sa.Column("persian_script_char_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("analysis_pages", sa.Column("alphabetic_char_count", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("analysis_pages", "alphabetic_char_count")
    op.drop_column("analysis_pages", "persian_script_char_count")
    op.drop_column("analysis_pages", "word_count")
    op.drop_column("analysis_pages", "h1_count")
    op.drop_column("analysis_pages", "meta_robots")
    op.drop_column("analysis_pages", "canonical_url")
    op.drop_column("analysis_pages", "html_lang")

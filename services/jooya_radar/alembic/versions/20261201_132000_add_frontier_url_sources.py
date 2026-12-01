"""Add source links for globally deduplicated frontier entries.

Revision ID: 20261201_132000
Revises: 20261201_101000
"""
from alembic import op
import sqlalchemy as sa


revision = "20261201_132000"
down_revision = "20261201_101000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "frontier_url_sources",
        sa.Column("frontier_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("discovered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["frontier_id"], ["urls_frontier.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("frontier_id", "source_id", name="pk_frontier_url_sources"),
    )
    op.create_index(
        "idx_frontier_url_sources_source_id",
        "frontier_url_sources",
        ["source_id"],
    )
    op.execute(
        """
        INSERT INTO frontier_url_sources (frontier_id, source_id, discovered_at)
        SELECT id, source_id, COALESCE(created_at, NOW())
        FROM urls_frontier
        ON CONFLICT (frontier_id, source_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.drop_index("idx_frontier_url_sources_source_id", table_name="frontier_url_sources")
    op.drop_table("frontier_url_sources")

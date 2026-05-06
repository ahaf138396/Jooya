"""Redesign frontier indexes for scheduler and recrawl query paths.

Revision ID: 20260506_101500
Revises: 
Create Date: 2026-05-06 10:15:00
"""
from __future__ import annotations

from alembic import op

# revision identifiers, used by Alembic.
revision = "20260506_101500"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("idx_frontier_source_status", table_name="urls_frontier")
    op.create_index(
        "idx_frontier_source_status_scheduled",
        "urls_frontier",
        ["source_id", "status", "scheduled_for"],
    )
    op.create_index(
        "idx_frontier_source_depth_status",
        "urls_frontier",
        ["source_id", "depth", "status"],
    )


def downgrade() -> None:
    op.drop_index("idx_frontier_source_depth_status", table_name="urls_frontier")
    op.drop_index("idx_frontier_source_status_scheduled", table_name="urls_frontier")
    op.create_index("idx_frontier_source_status", "urls_frontier", ["source_id", "status"])

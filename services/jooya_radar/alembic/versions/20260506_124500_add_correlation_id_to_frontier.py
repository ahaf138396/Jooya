"""Add correlation_id to urls_frontier.

Revision ID: 20260506_124500
Revises: 20260506_101500
Create Date: 2026-05-06 12:45:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20260506_124500"
down_revision = "20260506_101500"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("urls_frontier", sa.Column("correlation_id", sa.String(length=36), nullable=True))


def downgrade() -> None:
    op.drop_column("urls_frontier", "correlation_id")

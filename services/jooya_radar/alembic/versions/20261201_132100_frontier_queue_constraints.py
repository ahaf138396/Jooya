"""Add the global frontier key and server-side insert defaults.

Revision ID: 20261201_132100
Revises: 20261201_132000
"""
from alembic import op
import sqlalchemy as sa


revision = "20261201_132100"
down_revision = "20261201_132000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_frontier_url_task_kind "
        "ON public.urls_frontier (url, task_kind)"
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conrelid = 'public.urls_frontier'::regclass
                  AND conname = 'uq_frontier_url_source'
            ) THEN
                ALTER TABLE public.urls_frontier DROP CONSTRAINT uq_frontier_url_source;
            END IF;
        END;
        $$
        """
    )
    op.alter_column(
        "urls_frontier",
        "fail_count",
        existing_type=sa.Integer(),
        server_default=sa.text("0"),
    )
    op.alter_column(
        "urls_frontier",
        "created_at",
        existing_type=sa.DateTime(timezone=True),
        server_default=sa.func.now(),
    )
    op.alter_column(
        "urls_frontier",
        "updated_at",
        existing_type=sa.DateTime(timezone=True),
        server_default=sa.func.now(),
    )


def downgrade() -> None:
    op.alter_column("urls_frontier", "updated_at", existing_type=sa.DateTime(timezone=True), server_default=None)
    op.alter_column("urls_frontier", "created_at", existing_type=sa.DateTime(timezone=True), server_default=None)
    op.alter_column("urls_frontier", "fail_count", existing_type=sa.Integer(), server_default=None)
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conrelid = 'public.urls_frontier'::regclass
                  AND conname = 'uq_frontier_url_task_kind'
            ) THEN
                ALTER TABLE public.urls_frontier DROP CONSTRAINT uq_frontier_url_task_kind;
            ELSE
                DROP INDEX IF EXISTS public.uq_frontier_url_task_kind;
            END IF;
        END;
        $$
        """
    )
    op.create_unique_constraint(
        "uq_frontier_url_source",
        "urls_frontier",
        ["url", "source_id", "task_kind"],
    )

"""add users and auth refresh/audit tables

Revision ID: 20260518_130000
Revises: 20260518_120000
Create Date: 2026-05-18 13:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from radar.domain.services.auth_service import hash_password


revision = "20260518_130000"
down_revision = "20260518_120000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    user_role_enum = postgresql.ENUM("admin", name="userrole", create_type=False)
    user_role_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role_enum, nullable=False, server_default="admin"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # اصلاح شده: استفاده از کانکشن مستقیم برای اجرای کوئری به همراه پارامترها
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO users (username, password_hash, role, is_active, must_change_password, created_at, updated_at)
            VALUES (:username, :password_hash, :role, true, true, NOW(), NOW())
            ON CONFLICT (username) DO NOTHING
            """
        ),
        {"username": "admin", "password_hash": hash_password("1234"), "role": "admin"},
    )

    op.create_table(
        "auth_refresh_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("jti", sa.String(length=36), nullable=False, unique=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_auth_refresh_tokens_user_id", "auth_refresh_tokens", ["user_id"])
    op.create_index("idx_auth_refresh_tokens_expires_at", "auth_refresh_tokens", ["expires_at"])

    op.create_table(
        "auth_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_auth_audit_logs_created_at", "auth_audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_auth_audit_logs_created_at", table_name="auth_audit_logs")
    op.drop_table("auth_audit_logs")

    op.drop_index("idx_auth_refresh_tokens_expires_at", table_name="auth_refresh_tokens")
    op.drop_index("idx_auth_refresh_tokens_user_id", table_name="auth_refresh_tokens")
    op.drop_table("auth_refresh_tokens")

    op.drop_table("users")
    postgresql.ENUM(name="userrole").drop(op.get_bind(), checkfirst=True)

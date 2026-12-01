"""ORM models and enums for Radar."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    func,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Mapped, mapped_column, relationship

from radar.infra.db import Base


class SourceKind(str, Enum):
    WEBSITE = "WEBSITE"
    RSS = "RSS"
    API = "API"


class FrontierStatus(str, Enum):
    PENDING = "PENDING"
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    FAILED = "FAILED"
    SKIPPED_ROBOTS = "SKIPPED_ROBOTS"


class TaskKind(str, Enum):
    PAGE = "PAGE"
    SITEMAP_INDEX = "SITEMAP_INDEX"
    SITEMAP_URLSET = "SITEMAP_URLSET"


class ErrorCategory(str, Enum):
    NETWORK = "NETWORK"
    ROBOTS = "ROBOTS"
    TIMEOUT = "TIMEOUT"
    HTTP_ERROR = "HTTP_ERROR"
    DNS = "DNS"
    INVALID_MIME = "INVALID_MIME"
    UNEXPECTED = "UNEXPECTED"


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[SourceKind] = mapped_column(SAEnum(SourceKind), nullable=False)
    seed_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    sitemap_url: Mapped[Optional[str]] = mapped_column(String(2048))
    language: Mapped[Optional[str]] = mapped_column(String(10))
    category: Mapped[Optional[str]] = mapped_column(String(50))
    priority: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    crawl_policy: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    stats: Mapped["SourceStats"] = relationship("SourceStats", back_populates="source", uselist=False)
    frontier_entries: Mapped[list["UrlFrontier"]] = relationship("UrlFrontier", back_populates="source")


class UrlFrontier(Base):
    __tablename__ = "urls_frontier"
    __table_args__ = (
        UniqueConstraint("url", "task_kind", name="uq_frontier_url_task_kind"),
        Index("idx_frontier_source_status_scheduled", "source_id", "status", "scheduled_for"),
        Index("idx_frontier_source_depth_status", "source_id", "depth", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), nullable=False)
    task_kind: Mapped[TaskKind] = mapped_column(SAEnum(TaskKind), default=TaskKind.PAGE, nullable=False)
    depth: Mapped[int] = mapped_column(Integer, default=0)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[FrontierStatus] = mapped_column(SAEnum(FrontierStatus), default=FrontierStatus.PENDING)
    scheduled_for: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    correlation_id: Mapped[Optional[str]] = mapped_column(String(36))
    fail_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_http_status: Mapped[Optional[int]] = mapped_column(Integer)
    last_error_code: Mapped[Optional[str]] = mapped_column(String(50))
    error_category: Mapped[Optional[ErrorCategory]] = mapped_column(
        SAEnum(ErrorCategory, name="errorcategory")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    source: Mapped[Source] = relationship("Source", back_populates="frontier_entries")


class FrontierUrlSource(Base):
    """Track every source associated with a globally deduplicated frontier URL."""

    __tablename__ = "frontier_url_sources"
    __table_args__ = (Index("idx_frontier_url_sources_source_id", "source_id"),)

    frontier_id: Mapped[int] = mapped_column(
        ForeignKey("urls_frontier.id", ondelete="CASCADE"), primary_key=True
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True
    )
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class RobotsCache(Base):
    __tablename__ = "robots_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    host: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    robots_txt: Mapped[Optional[str]] = mapped_column(Text)
    fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    crawl_delay: Mapped[Optional[int]] = mapped_column(Integer)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True)
    parse_error: Mapped[Optional[str]] = mapped_column(Text)


class SourceStats(Base):
    __tablename__ = "source_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), unique=True)
    total_discovered_urls: Mapped[int] = mapped_column(Integer, default=0)
    total_scheduled_urls: Mapped[int] = mapped_column(Integer, default=0)
    total_failed_urls: Mapped[int] = mapped_column(Integer, default=0)
    success_rate: Mapped[Optional[float]] = mapped_column()
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_failure_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    source: Mapped[Source] = relationship("Source", back_populates="stats")



class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("idx_refresh_tokens_user_id", "user_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class UserRole(str, Enum):
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    role: Mapped[UserRole] = mapped_column(
        SAEnum(
            UserRole,
            name="userrole",
            values_callable=lambda enum: [e.value for e in enum],
        ),
        default=UserRole.ADMIN,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )


class AuthRefreshToken(Base):
    __tablename__ = "auth_refresh_tokens"
    __table_args__ = (
        Index("idx_auth_refresh_tokens_user_id", "user_id"),
        Index("idx_auth_refresh_tokens_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AuthAuditLog(Base):
    __tablename__ = "auth_audit_logs"
    __table_args__ = (Index("idx_auth_audit_logs_created_at", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[Optional[str]] = mapped_column(String(255))
    ip_address: Mapped[Optional[str]] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ApiErrorEvent(Base):
    __tablename__ = "api_error_events"
    __table_args__ = (Index("idx_api_error_events_created_at", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trace_id: Mapped[Optional[str]] = mapped_column(String(36))
    path: Mapped[str] = mapped_column(String(2048), nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    error_code: Mapped[Optional[str]] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AnalysisRun(Base):
    """An operator-started website assessment, isolated from Radar Sources."""

    __tablename__ = "analysis_runs"
    __table_args__ = (Index("idx_analysis_runs_created_at", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    original_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    root_host: Mapped[str] = mapped_column(String(255), nullable=False)
    mode: Mapped[str] = mapped_column(String(8), nullable=False, default="LIVE")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="QUEUED")
    max_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    discovered_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    attempted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    successful_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    error_summary: Mapped[Optional[str]] = mapped_column(Text)
    scoring_version: Mapped[str] = mapped_column(String(32), nullable=False, default="unscored-v1")
    result_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class AnalysisPage(Base):
    """A unique page attempt and its captured extraction evidence for one run."""

    __tablename__ = "analysis_pages"
    __table_args__ = (
        UniqueConstraint("run_id", "url", name="uq_analysis_page_run_url"),
        Index("idx_analysis_pages_run_id", "run_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    final_url: Mapped[Optional[str]] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    http_status: Mapped[Optional[int]] = mapped_column(Integer)
    content_type: Mapped[Optional[str]] = mapped_column(String(255))
    title: Mapped[Optional[str]] = mapped_column(Text)
    description: Mapped[Optional[str]] = mapped_column(Text)
    html_lang: Mapped[Optional[str]] = mapped_column(String(32))
    canonical_url: Mapped[Optional[str]] = mapped_column(String(2048))
    meta_robots: Mapped[Optional[str]] = mapped_column(String(255))
    h1_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    persian_script_char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    alphabetic_char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    headings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    links: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    error: Mapped[Optional[str]] = mapped_column(String(255))
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


__all__ = [
    "AnalysisRun",
    "AnalysisPage",
    "Source",
    "UrlFrontier",
    "RobotsCache",
    "SourceStats",
    "SourceKind",
    "FrontierStatus",
    "TaskKind",
    "ErrorCategory",
    "ApiErrorEvent",
    "RefreshToken",
    "User",
    "UserRole",
    "AuthRefreshToken",
    "AuthAuditLog",
    "insert",
]

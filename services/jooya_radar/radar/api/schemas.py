"""Pydantic schemas for API requests/responses."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from radar.domain.models import ErrorCategory, FrontierStatus, SourceKind


class Pagination(BaseModel):
    page: int = 1
    page_size: int = 20


class SourceBase(BaseModel):
    name: str
    kind: SourceKind
    seed_url: str
    sitemap_url: Optional[str] = None
    language: Optional[str] = None
    category: Optional[str] = None
    priority: int = 0
    crawl_policy: Optional[Dict[str, Any]] = None


class SourceCreate(SourceBase):
    pass


class SourceUpdate(BaseModel):
    name: Optional[str] = None
    sitemap_url: Optional[str] = None
    language: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[int] = None
    is_active: Optional[bool] = None
    crawl_policy: Optional[Dict[str, Any]] = None


class SourceRead(SourceBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True,
    }


class SourceListResponse(BaseModel):
    items: list[SourceRead]
    total_count: int
    page: int
    page_size: int
    total_pages: int


class FrontierEntry(BaseModel):
    id: int
    url: str
    source_id: int
    depth: int
    priority: int
    status: FrontierStatus
    error_category: ErrorCategory | None = None

    model_config = {
        "from_attributes": True,
    }


class StatsRead(BaseModel):
    source_id: int
    total_discovered_urls: int
    total_scheduled_urls: int
    total_failed_urls: int
    success_rate: Optional[float] = None
    last_success_at: Optional[datetime] = None
    last_failure_at: Optional[datetime] = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class SchedulerRunResponse(BaseModel):
    sources: int
    scheduled: int


class ScheduledCountResponse(BaseModel):
    scheduled: int


class DiscoveryRefreshResponse(BaseModel):
    discovered: int
    scheduled: int


class HealthResponse(BaseModel):
    status: str


class ReadyResponse(BaseModel):
    status: str


class RootResponse(BaseModel):
    service: str
    version: str


class ValidationRequest(BaseModel):
    url: str


class ValidationResponse(BaseModel):
    host: str
    source_id: Optional[int]
    robots_allowed: bool
    normalized_url: str


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    detail: Optional[Any] = None
    trace_id: Optional[str] = None

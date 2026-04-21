"""Pydantic schemas for API requests/responses."""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, Literal, Optional

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, field_validator

from radar.domain.models import ErrorCategory, FrontierStatus, SourceKind


class Pagination(BaseModel):
    page: int = Field(default=1, gt=0, description="Page number (1-based).")
    page_size: int = Field(default=20, gt=0, description="Number of items per page.")


class SourceBase(BaseModel):
    name: str = Field(..., min_length=1, description="Human-readable source name.")
    kind: SourceKind = Field(..., description="Source type (must be a SourceKind enum).")
    seed_url: HttpUrl = Field(..., description="Primary seed URL for discovery.")
    sitemap_url: Optional[HttpUrl] = Field(
        default=None,
        description="Optional sitemap URL used for bulk URL discovery.",
    )
    language: Optional[str] = Field(default=None, description="Optional language code.")
    category: Optional[str] = Field(
        default=None,
        description="Optional business/category label.",
    )
    priority: int = Field(default=0, description="Scheduling priority for this source.")
    crawl_policy: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional per-source crawling policy overrides.",
    )


class SourceCreate(SourceBase):
    pass


class SourceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, description="Optional new source name.")
    sitemap_url: Optional[HttpUrl] = Field(
        default=None,
        description="Optional updated sitemap URL.",
    )
    language: Optional[str] = Field(default=None, description="Optional updated language code.")
    category: Optional[str] = Field(default=None, description="Optional updated category label.")
    priority: Optional[int] = Field(default=None, description="Optional updated priority.")
    is_active: Optional[bool] = Field(
        default=None,
        description="Optional activation status toggle.",
    )
    crawl_policy: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional replacement crawl policy.",
    )


class SourceRead(SourceBase):
    id: int = Field(..., gt=0, description="Positive source identifier.")
    is_active: bool = Field(..., description="Whether source is active.")
    created_at: AwareDatetime = Field(..., description="Creation timestamp in UTC.")
    updated_at: AwareDatetime = Field(..., description="Last update timestamp in UTC.")

    @field_validator("created_at", "updated_at")
    @classmethod
    def ensure_utc(cls, value: AwareDatetime) -> AwareDatetime:
        if value.utcoffset() != timedelta(0):
            raise ValueError("datetime must be UTC (offset +00:00)")
        return value

    model_config = {
        "from_attributes": True,
    }


class PaginationMeta(BaseModel):
    page: int = Field(..., gt=0, description="Current page number.")
    page_size: int = Field(..., gt=0, description="Current page size.")
    total: int = Field(..., ge=0, description="Total matched items.")
    has_next: bool = Field(..., description="Whether there is a next page.")


class SourceListResponse(BaseModel):
    items: list[SourceRead] = Field(..., description="Paginated source entries.")
    meta: PaginationMeta = Field(..., description="Pagination metadata.")


class FrontierEntry(BaseModel):
    id: int = Field(..., gt=0, description="Positive frontier entry identifier.")
    url: HttpUrl = Field(..., description="Discovered URL.")
    source_id: int = Field(..., gt=0, description="Owning source identifier.")
    depth: int = Field(..., ge=0, description="Crawl depth from seed.")
    priority: int = Field(..., description="Scheduler priority score.")
    status: FrontierStatus = Field(
        ...,
        description="Frontier status (must be a FrontierStatus enum).",
    )
    error_category: Optional[ErrorCategory] = Field(
        default=None,
        description="Optional failure category (ErrorCategory enum).",
    )

    model_config = {
        "from_attributes": True,
    }


class StatsRead(BaseModel):
    source_id: int = Field(..., gt=0, description="Positive source identifier.")
    total_discovered_urls: int = Field(..., ge=0, description="Discovered URL count.")
    total_scheduled_urls: int = Field(..., ge=0, description="Scheduled URL count.")
    total_failed_urls: int = Field(..., ge=0, description="Failed URL count.")
    success_rate: Optional[float] = Field(
        default=None,
        ge=0,
        le=1,
        description="Optional success ratio in range [0, 1].",
    )
    last_success_at: Optional[AwareDatetime] = Field(
        default=None,
        description="Optional most recent successful crawl time in UTC.",
    )
    last_failure_at: Optional[AwareDatetime] = Field(
        default=None,
        description="Optional most recent failed crawl time in UTC.",
    )
    updated_at: AwareDatetime = Field(..., description="Stats refresh time in UTC.")

    @field_validator("last_success_at", "last_failure_at", "updated_at")
    @classmethod
    def ensure_utc(cls, value: Optional[AwareDatetime]) -> Optional[AwareDatetime]:
        if value is not None and value.utcoffset() != timedelta(0):
            raise ValueError("datetime must be UTC (offset +00:00)")
        return value

    model_config = {"from_attributes": True}


class SchedulerRunResponse(BaseModel):
    sources: int = Field(..., ge=0, description="Number of scanned sources.")
    scheduled: int = Field(..., ge=0, description="Number of scheduled URLs.")


class ScheduledCountResponse(BaseModel):
    scheduled: int = Field(..., ge=0, description="Number of scheduled URLs.")


class OperationResponse(BaseModel):
    count: int = Field(..., ge=0, description="Number of affected URLs/items.")
    source_id: Optional[int] = Field(
        default=None,
        gt=0,
        description="Optional source identifier for scoped operations.",
    )
    operation: str = Field(..., min_length=1, description="Stable operation name.")
    status: Literal["ok"] = Field(default="ok", description="Operation status.")


class DiscoveryRefreshResponse(BaseModel):
    discovered: int = Field(..., ge=0, description="Number of discovered URLs.")
    scheduled: int = Field(..., ge=0, description="Number of scheduled URLs.")


class HealthResponse(BaseModel):
    status: str = Field(..., min_length=1, description="Health status string.")


class ReadyResponse(BaseModel):
    status: str = Field(..., min_length=1, description="Readiness status string.")


class RootResponse(BaseModel):
    service: str = Field(..., min_length=1, description="Service name.")
    version: str = Field(..., min_length=1, description="Service version.")


class ValidationRequest(BaseModel):
    url: HttpUrl = Field(..., description="URL to validate.")


class ValidationResponse(BaseModel):
    host: str = Field(..., min_length=1, description="Resolved host from input URL.")
    source_id: Optional[int] = Field(
        default=None,
        gt=0,
        description="Optional matched source identifier.",
    )
    robots_allowed: bool = Field(..., description="Whether robots.txt allows crawling.")
    normalized_url: HttpUrl = Field(..., description="Normalized validated URL.")


class ErrorResponse(BaseModel):
    error_code: str = Field(..., min_length=1, description="Stable application error code.")
    message: str = Field(..., min_length=1, description="Human-readable error message.")
    detail: Optional[Any] = Field(default=None, description="Optional structured error detail.")
    trace_id: Optional[str] = Field(
        default=None,
        description="Optional request trace identifier.",
    )
    model_config = ConfigDict(extra="forbid")

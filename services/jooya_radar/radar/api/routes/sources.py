"""Routes for managing sources."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from radar.api import schemas
from radar.api.deps import get_scheduler_service, get_sources_service, get_stats_service
from radar.api.error_contracts import ERROR_RESPONSES, build_error_detail, with_not_found
from radar.domain.models import SourceKind
from radar.domain.services.scheduler_service import SchedulerService
from radar.domain.services.sources_service import SourcesService
from radar.domain.services.stats_service import StatsService

router = APIRouter(prefix="/sources", tags=["sources"])


@router.post("", response_model=schemas.SourceRead, responses=ERROR_RESPONSES)
def create_source(payload: schemas.SourceCreate, sources_service: SourcesService = Depends(get_sources_service)):
    try:
        return sources_service.create_source(
            **payload.model_dump(mode="json")
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=build_error_detail(
                "SOURCE_CREATE_INVALID",
                "Invalid source payload.",
                detail=str(exc),
            ),
        )


@router.get("", response_model=schemas.SourceListResponse, responses=ERROR_RESPONSES)
def list_sources(
    is_active: bool | None = None,
    kind: SourceKind | None = None,
    page: int = 1,
    page_size: int = 20,
    sources_service: SourcesService = Depends(get_sources_service),
):
    try:
        payload = sources_service.list_sources_paginated(is_active=is_active, kind=kind, page=page, page_size=page_size)
        total = int(payload.get("total_count", 0))
        current_page = int(payload.get("page", page))
        current_page_size = int(payload.get("page_size", page_size))
        return {
            "items": payload.get("items", []),
            "meta": {
                "page": current_page,
                "page_size": current_page_size,
                "total": total,
                "has_next": (current_page * current_page_size) < total,
            },
        }
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=build_error_detail(
                "SOURCE_LIST_INVALID_PARAMS",
                "Invalid pagination or filter parameters.",
                detail=str(exc),
            ),
        )


@router.get("/{source_id}", response_model=schemas.SourceRead, responses=with_not_found())
def get_source(source_id: int, sources_service: SourcesService = Depends(get_sources_service)):
    source = sources_service.get(source_id)
    if not source:
        raise HTTPException(
            status_code=404,
            detail=build_error_detail(
                "SOURCE_NOT_FOUND",
                "Source not found.",
                detail={"source_id": source_id},
            ),
        )
    return source


@router.patch("/{source_id}", response_model=schemas.SourceRead, responses=ERROR_RESPONSES)
def update_source(source_id: int, payload: schemas.SourceUpdate, sources_service: SourcesService = Depends(get_sources_service)):
    try:
        return sources_service.update_source(
            source_id,
            **{
                k: v
                for k, v in payload.model_dump(mode="json").items()
                if v is not None
            },
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=build_error_detail(
                "SOURCE_UPDATE_INVALID",
                "Invalid source update payload.",
                detail=str(exc),
            ),
        )


@router.post("/{source_id}/enable", response_model=schemas.SourceRead, responses=ERROR_RESPONSES)
def enable_source(source_id: int, sources_service: SourcesService = Depends(get_sources_service)):
    return sources_service.enable(source_id)


@router.post("/{source_id}/disable", response_model=schemas.SourceRead, responses=ERROR_RESPONSES)
def disable_source(source_id: int, sources_service: SourcesService = Depends(get_sources_service)):
    return sources_service.disable(source_id)


@router.post("/{source_id}/reschedule-seeds", response_model=schemas.OperationResponse, responses=ERROR_RESPONSES)
def reschedule_seeds(
    source_id: int,
    scheduler: SchedulerService = Depends(get_scheduler_service),
):
    if scheduler.unit_of_work:
        with scheduler.unit_of_work.transactional():
            count = scheduler.schedule_seeds_for_source(
                source_id=source_id,
                now=datetime.now(timezone.utc),
                remaining_global=scheduler.max_global_per_run,
            )
    else:
        count = scheduler.schedule_seeds_for_source(
            source_id=source_id,
            now=datetime.now(timezone.utc),
            remaining_global=scheduler.max_global_per_run,
        )
    return schemas.OperationResponse(count=count, source_id=source_id, operation="reschedule_seeds")


@router.get("/{source_id}/stats", response_model=schemas.StatsRead, responses=with_not_found())
def get_source_stats(source_id: int, stats_service: StatsService = Depends(get_stats_service)):
    try:
        return stats_service.refresh_stats_for_source(source_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=build_error_detail(
                "SOURCE_STATS_NOT_FOUND",
                "Source stats not found.",
                detail={"source_id": source_id, "reason": str(exc)},
            ),
        )

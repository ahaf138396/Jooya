"""Routes for scheduler controls."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request

from radar.api import schemas
from radar.api.error_contracts import ERROR_RESPONSES, build_error_detail, with_not_found
from radar.api.deps import get_scheduler_service, require_role
from radar.domain.services.scheduler_service import SchedulerService, SourceNotFoundError

router = APIRouter(dependencies=[Depends(require_role("admin"))], prefix="/scheduler", tags=["scheduler"])


@router.post("/run-once", response_model=schemas.SchedulerRunResponse, responses=ERROR_RESPONSES)
def run_scheduler_once(request: Request, scheduler: SchedulerService = Depends(get_scheduler_service)):
    result = scheduler.run_scheduler_iteration(correlation_id=getattr(request.state, "trace_id", None))
    return schemas.SchedulerRunResponse(**result)


@router.post("/source/{source_id}/force-recrawl", response_model=schemas.OperationResponse, responses=with_not_found())
def force_recrawl(source_id: int, request: Request, scheduler: SchedulerService = Depends(get_scheduler_service)):
    try:
        count = scheduler.force_recrawl(source_id, datetime.now(timezone.utc), correlation_id=getattr(request.state, "trace_id", None))
    except SourceNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=build_error_detail(
                "SOURCE_NOT_FOUND",
                "Source not found.",
                detail={"source_id": source_id},
            ),
        ) from None
    return schemas.OperationResponse(count=count, source_id=source_id, operation="force_recrawl")

"""Routes for scheduler controls."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from radar.api import schemas
from radar.api.error_contracts import ERROR_RESPONSES
from radar.api.deps import get_scheduler_service
from radar.domain.services.scheduler_service import SchedulerService

router = APIRouter(prefix="/scheduler", tags=["scheduler"])


@router.post("/run-once", response_model=schemas.SchedulerRunResponse, responses=ERROR_RESPONSES)
def run_scheduler_once(scheduler: SchedulerService = Depends(get_scheduler_service)):
    result = scheduler.run_scheduler_iteration()
    return schemas.SchedulerRunResponse(**result)


@router.post("/source/{source_id}/force-recrawl", response_model=schemas.OperationResponse, responses=ERROR_RESPONSES)
def force_recrawl(source_id: int, scheduler: SchedulerService = Depends(get_scheduler_service)):
    count = scheduler.force_recrawl(source_id, datetime.now(timezone.utc))
    return schemas.OperationResponse(count=count, source_id=source_id, operation="force_recrawl")

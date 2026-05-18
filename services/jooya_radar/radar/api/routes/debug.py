"""Debug endpoints for frontier and stats."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from radar.api import schemas
from radar.api.error_contracts import ERROR_RESPONSES
from radar.api.deps import get_scheduler_service, require_role
from radar.domain.models import FrontierStatus
from radar.domain.services.scheduler_service import SchedulerService

router = APIRouter(dependencies=[Depends(require_role("admin"))], prefix="/debug", tags=["debug"])


@router.get("/frontier/sample", response_model=list[schemas.FrontierEntry], responses=ERROR_RESPONSES)
def frontier_sample(
    source_id: int | None = None,
    status: FrontierStatus | None = None,
    limit: int = 10,
    scheduler: SchedulerService = Depends(get_scheduler_service),
):
    return scheduler.frontier_repo.sample(source_id=source_id, status=status, limit=limit)



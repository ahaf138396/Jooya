"""Routes for statistics aggregation."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from radar.api import schemas
from radar.api.error_contracts import ERROR_RESPONSES
from radar.api.deps import require_authenticated_user,  get_stats_service
from radar.domain.services.stats_service import StatsService

router = APIRouter(dependencies=[Depends(require_authenticated_user)], prefix="/stats", tags=["stats"])


@router.get("/sources", response_model=list[schemas.StatsRead], responses=ERROR_RESPONSES)
def list_source_stats(stats_service: StatsService = Depends(get_stats_service)):
    return stats_service.refresh_stats_for_all_sources()

"""Routes for discovery actions."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from radar.api import schemas
from radar.api.deps import require_authenticated_user,  get_discovery_service, get_robots_service, get_scheduler_service, get_sources_service
from radar.api.error_contracts import ERROR_RESPONSES, build_error_detail, with_not_found
from radar.domain.models import FrontierStatus, TaskKind
from radar.domain.services.discovery_service import DiscoveryService
from radar.domain.services.robots_service import RobotsService
from radar.domain.services.scheduler_service import SchedulerService
from radar.domain.services.sources_service import SourcesService
from radar.utils.urls import get_host, normalize_url

router = APIRouter(dependencies=[Depends(require_authenticated_user)], prefix="/discovery", tags=["discovery"])


@router.post("/{source_id}/sitemap/refresh", response_model=schemas.OperationResponse, responses=with_not_found())
def refresh_sitemap(
    source_id: int,
    discovery: DiscoveryService = Depends(get_discovery_service),
    scheduler: SchedulerService = Depends(get_scheduler_service),
    sources_service: SourcesService = Depends(get_sources_service),
):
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
    urls = discovery.discover_from_sitemap(source)
    payload = [
        {
            "url": url,
            "source_id": source.id,
            "task_kind": TaskKind.SITEMAP_URLSET,
            "depth": 1,
            "priority": source.priority,
            "status": FrontierStatus.SCHEDULED,
            "scheduled_for": None,
        }
        for url in urls
    ]
    count = len(payload)
    if payload:
        if scheduler.unit_of_work:
            with scheduler.unit_of_work.transactional():
                scheduler.frontier_repo.upsert_frontier_entries(payload)
        else:
            scheduler.frontier_repo.upsert_frontier_entries(payload)
    return schemas.OperationResponse(count=count, source_id=source_id, operation="refresh_sitemap")


@router.post("/{source_id}/seed/refresh", response_model=schemas.OperationResponse, responses=ERROR_RESPONSES)
def refresh_seeds(source_id: int, scheduler: SchedulerService = Depends(get_scheduler_service)):
    if scheduler.unit_of_work:
        with scheduler.unit_of_work.transactional():
            scheduled = scheduler.schedule_seeds_for_source(source_id, remaining_global=scheduler.max_global_per_run)
    else:
        scheduled = scheduler.schedule_seeds_for_source(source_id, remaining_global=scheduler.max_global_per_run)
    return schemas.OperationResponse(count=scheduled, source_id=source_id, operation="refresh_seed")


@router.post("/validate-url", response_model=schemas.ValidationResponse, responses=ERROR_RESPONSES)
def validate_url(
    payload: schemas.ValidationRequest,
    robots_service: RobotsService = Depends(get_robots_service),
    sources_service: SourcesService = Depends(get_sources_service),
):
    normalized = normalize_url(payload.url)
    host = get_host(normalized)
    source_id = None
    for source in sources_service.list_sources():
        if get_host(source.seed_url) == host:
            source_id = source.id
            break
    allowed = robots_service.is_allowed(normalized)
    return schemas.ValidationResponse(host=host, source_id=source_id, robots_allowed=allowed, normalized_url=normalized)

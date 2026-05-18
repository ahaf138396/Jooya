"""Shared FastAPI dependencies."""
from __future__ import annotations

from collections.abc import Generator

import httpx
from fastapi import Depends
from sqlalchemy.orm import Session

from radar.config import get_settings
from radar.domain.services.discovery_service import DiscoveryService
from radar.domain.services.robots_service import RobotsService
from radar.domain.services.scheduler_service import SchedulerService
from radar.domain.services.sources_service import SourcesService
from radar.domain.services.stats_service import StatsService
from radar.infra.db import get_db_session
from radar.infra.repositories.frontier_repo import FrontierRepository
from radar.infra.repositories.robots_repo import RobotsRepository
from radar.infra.repositories.sources_repo import SourcesRepository
from radar.infra.repositories.stats_repo import StatsRepository
from radar.infra.unit_of_work import UnitOfWork


def get_db(dep_session: Session = Depends(get_db_session)) -> Session:
    return dep_session


def get_sources_service(session: Session = Depends(get_db)) -> SourcesService:
    return SourcesService(SourcesRepository(session))


def get_discovery_service() -> Generator[DiscoveryService, None, None]:
    client = httpx.Client(timeout=10)
    discovery_service = DiscoveryService(http_client=client)
    try:
        yield discovery_service
    finally:
        client.close()


def get_scheduler_service(
    session: Session = Depends(get_db), discovery_service: DiscoveryService = Depends(get_discovery_service)
) -> SchedulerService:
    settings = get_settings()
    return SchedulerService(
        sources_repo=SourcesRepository(session),
        frontier_repo=FrontierRepository(session),
        discovery_service=discovery_service,
        max_seeds_per_run=settings.radar_max_seeds_per_source_per_run,
        max_recrawl_per_run=settings.radar_max_recrawl_per_source_per_run,
        max_frontier_per_source=settings.radar_max_frontier_per_source,
        max_global_per_run=settings.radar_scheduler_global_limit_per_run,
        worker_concurrency_hint=settings.radar_worker_concurrency_hint,
        unit_of_work=UnitOfWork(session),
    )


def get_robots_service(session: Session = Depends(get_db)) -> RobotsService:
    return RobotsService(RobotsRepository(session))


def get_stats_service(session: Session = Depends(get_db)) -> StatsService:
    return StatsService(SourcesRepository(session), FrontierRepository(session), StatsRepository(session))

from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi import HTTPException
from radar.api.auth.tokens import decode_and_validate

_bearer = HTTPBearer(auto_error=False)

def require_authenticated_user(credentials: HTTPAuthorizationCredentials = Depends(_bearer)) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    return decode_and_validate(credentials.credentials, "access")


def require_role(role: str):
    def _require_role(user: dict = Depends(require_authenticated_user)) -> dict:
        if (user.get("role") or "").lower() != role.lower():
            raise HTTPException(status_code=403, detail=f"Requires role: {role}")
        return user

    return _require_role

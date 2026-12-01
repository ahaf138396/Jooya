"""Shared FastAPI dependencies."""
from __future__ import annotations

from collections.abc import Generator

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from radar.api.auth.tokens import decode_and_validate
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


API_PREFIX = "/api/radar/v1"
_bearer = HTTPBearer(auto_error=False)


def _normalize_path(path: str) -> str:
    if path != "/":
        return path.rstrip("/")
    return path


def _path_matches_exemption(path: str, exempt_path: str) -> bool:
    normalized_path = _normalize_path(path)
    normalized_exempt = _normalize_path(exempt_path)
    if normalized_exempt.endswith("/**"):
        prefix = normalized_exempt[:-3].rstrip("/")
        return normalized_path == prefix or normalized_path.startswith(f"{prefix}/")
    return normalized_path == normalized_exempt


def is_auth_exempt_path(path: str, exempt_paths: list[str]) -> bool:
    return any(_path_matches_exemption(path, exempt_path) for exempt_path in exempt_paths)


def require_authenticated_user(credentials: HTTPAuthorizationCredentials = Depends(_bearer)) -> dict:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    return decode_and_validate(credentials.credentials, "access")


def require_authenticated_api_user(
    request: Request, credentials: HTTPAuthorizationCredentials = Depends(_bearer)
) -> dict | None:
    """Protect Radar API routes by default, allowing only configured public paths."""
    path = _normalize_path(request.url.path)
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if not path.startswith(f"{API_PREFIX}/") and path != API_PREFIX:
        return None
    if is_auth_exempt_path(path, settings.resolved_auth_exempt_paths):
        return None
    claims = require_authenticated_user(credentials)
    if claims.get("must_change_password") and path not in {
        f"{API_PREFIX}/auth/me",
        f"{API_PREFIX}/auth/change-password",
        f"{API_PREFIX}/auth/logout",
        f"{API_PREFIX}/auth/refresh",
    }:
        raise HTTPException(status_code=403, detail="Password change required")
    return claims


def require_role(role: str):
    def _require_role(user: dict = Depends(require_authenticated_user)) -> dict:
        if (user.get("role") or "").lower() != role.lower():
            raise HTTPException(status_code=403, detail=f"Requires role: {role}")
        return user

    return _require_role

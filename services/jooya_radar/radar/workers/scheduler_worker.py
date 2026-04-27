"""Background scheduler worker."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from radar.config import get_settings
from radar.domain.services.discovery_service import DiscoveryService
from radar.domain.services.scheduler_service import SchedulerService
from radar.infra.db import SessionLocal
from radar.infra.repositories.frontier_repo import FrontierRepository
from radar.infra.repositories.sources_repo import SourcesRepository
from radar.infra.unit_of_work import UnitOfWork


def main() -> None:
    settings = get_settings()
    last_discovery_refresh = datetime.fromtimestamp(0, tz=timezone.utc)
    while True:
        with SessionLocal() as session:
            discovery_service = DiscoveryService()
            try:
                scheduler = SchedulerService(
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
                now = datetime.now(timezone.utc)
                scheduler.run_scheduler_iteration(now, global_budget=settings.radar_scheduler_global_limit_per_run)
                if now - last_discovery_refresh >= timedelta(seconds=settings.radar_discovery_refresh_interval_seconds):
                    scheduler.refresh_discovery_for_sources(now, global_budget=settings.radar_scheduler_global_limit_per_run)
                    last_discovery_refresh = now
            finally:
                discovery_service.close()
        time.sleep(settings.radar_scheduler_interval_seconds)


if __name__ == "__main__":
    main()

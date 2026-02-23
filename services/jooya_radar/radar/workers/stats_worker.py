"""Worker to refresh stats aggregation."""
from __future__ import annotations

import time

from radar.config import get_settings
from radar.domain.services.stats_service import StatsService
from radar.infra.db import SessionLocal
from radar.infra.repositories.frontier_repo import FrontierRepository
from radar.infra.repositories.sources_repo import SourcesRepository
from radar.infra.repositories.stats_repo import StatsRepository


def main() -> None:
    settings = get_settings()
    while True:
        with SessionLocal() as session:
            service = StatsService(SourcesRepository(session), FrontierRepository(session), StatsRepository(session))
            service.refresh_stats_for_all_sources()
        time.sleep(settings.radar_stats_refresh_interval_seconds)


if __name__ == "__main__":
    main()

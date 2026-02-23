"""Worker to refresh robots.txt cache."""
from __future__ import annotations

import time
from datetime import datetime, timezone

from radar.config import get_settings
from radar.domain.services.robots_service import RobotsService
from radar.infra.db import SessionLocal
from radar.infra.repositories.robots_repo import RobotsRepository
from radar.utils.urls import get_host


def main() -> None:
    settings = get_settings()
    while True:
        with SessionLocal() as session:
            repo = RobotsRepository(session)
            service = RobotsService(repo)
            hosts = repo.hosts_needing_refresh(datetime.now(timezone.utc))
            for host in hosts:
                service.refresh_robots_for_host(host)
        time.sleep(settings.radar_robots_refresh_interval_seconds)


if __name__ == "__main__":
    main()

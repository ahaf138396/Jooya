"""Background data-retention maintenance worker."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete

from radar.config import get_settings
from radar.domain.models import ApiErrorEvent, FrontierStatus, SourceStats, UrlFrontier
from radar.infra.db import SessionLocal


def run_once() -> dict[str, int]:
    settings = get_settings()
    frontier_cutoff = datetime.now(timezone.utc) - timedelta(days=max(settings.radar_frontier_retention_days, 1))
    stats_cutoff = datetime.now(timezone.utc) - timedelta(days=max(settings.radar_stats_retention_days, 1))
    api_error_cutoff = datetime.now(timezone.utc) - timedelta(days=max(settings.radar_api_error_events_retention_days, 1))
    statuses = [FrontierStatus[s] for s in settings.resolved_radar_frontier_terminal_statuses if s in FrontierStatus.__members__]

    with SessionLocal() as session:
        frontier_deleted = session.execute(
            delete(UrlFrontier).where(UrlFrontier.status.in_(statuses), UrlFrontier.updated_at < frontier_cutoff)
        ).rowcount or 0
        stats_deleted = session.execute(delete(SourceStats).where(SourceStats.updated_at < stats_cutoff)).rowcount or 0
        api_deleted = session.execute(delete(ApiErrorEvent).where(ApiErrorEvent.created_at < api_error_cutoff)).rowcount or 0
        session.commit()

    return {"frontier_deleted": int(frontier_deleted), "stats_deleted": int(stats_deleted), "api_error_deleted": int(api_deleted)}


def main() -> None:
    settings = get_settings()
    while True:
        run_once()
        time.sleep(settings.radar_maintenance_interval_seconds)


if __name__ == "__main__":
    main()

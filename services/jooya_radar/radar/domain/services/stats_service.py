"""Stats aggregation service for sources."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from radar.domain.models import FrontierStatus, SourceStats
from radar.infra.repositories.frontier_repo import FrontierRepository
from radar.infra.repositories.sources_repo import SourcesRepository
from radar.infra.repositories.stats_repo import StatsRepository

logger = logging.getLogger(__name__)


class StatsService:
    def __init__(self, sources_repo: SourcesRepository, frontier_repo: FrontierRepository, stats_repo: StatsRepository) -> None:
        self.sources_repo = sources_repo
        self.frontier_repo = frontier_repo
        self.stats_repo = stats_repo

    def refresh_stats_for_source(self, source_id: int) -> SourceStats:
        source = self.sources_repo.get(source_id)
        if not source:
            raise ValueError("Source not found")
        total = self.frontier_repo.count_all(source_id)
        failed = self.frontier_repo.count_failed(source_id)
        counts = self.frontier_repo.counts_by_status(source_id)
        success_count = counts.get(FrontierStatus.DONE, 0)
        success_rate = float(success_count) / float(success_count + failed) if (success_count + failed) > 0 else None
        stats = self.stats_repo.get_by_source_id(source_id) or SourceStats(source_id=source_id)
        stats.total_discovered_urls = total
        stats.total_scheduled_urls = counts.get(FrontierStatus.SCHEDULED, 0) + counts.get(FrontierStatus.IN_PROGRESS, 0) + success_count
        stats.total_failed_urls = failed
        stats.success_rate = success_rate
        stats.last_success_at = self.frontier_repo.last_updated_for_status(source_id, FrontierStatus.DONE)
        stats.last_failure_at = self.frontier_repo.last_updated_for_status(source_id, FrontierStatus.FAILED)
        stats.updated_at = datetime.now(timezone.utc)
        updated = self.stats_repo.upsert(stats)
        logger.info("Stats refreshed", extra={"source_id": source_id})
        return updated

    def refresh_stats_for_all_sources(self) -> list[SourceStats]:
        sources = self.sources_repo.list()
        stats: list[SourceStats] = []
        for source in sources:
            stats.append(self.refresh_stats_for_source(source.id))
        return stats

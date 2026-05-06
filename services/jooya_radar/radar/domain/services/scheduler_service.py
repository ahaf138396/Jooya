"""Scheduler service for seeds and recrawls."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Iterable

from radar.domain.models import FrontierStatus, Source, TaskKind, UrlFrontier
from radar.domain.services.discovery_service import DiscoveryService
from radar.infra.repositories.frontier_repo import FrontierRepository
from radar.infra.repositories.sources_repo import SourcesRepository
from radar.infra.unit_of_work import UnitOfWork
logger = logging.getLogger(__name__)


class SourceNotFoundError(ValueError):
    """Raised when an operation references a source that does not exist."""


class SchedulerService:
    def __init__(
        self,
        sources_repo: SourcesRepository,
        frontier_repo: FrontierRepository,
        discovery_service: DiscoveryService,
        *,
        max_seeds_per_run: int = 50,
        max_recrawl_per_run: int = 100,
        max_frontier_per_source: int = 5000,
        max_global_per_run: int = 2000,
        worker_concurrency_hint: int = 1,
        unit_of_work: UnitOfWork | None = None,
    ) -> None:
        self.sources_repo = sources_repo
        self.frontier_repo = frontier_repo
        self.discovery_service = discovery_service
        self.max_seeds_per_run = max_seeds_per_run
        self.max_recrawl_per_run = max_recrawl_per_run
        self.max_frontier_per_source = max_frontier_per_source
        self.max_global_per_run = max_global_per_run
        self.worker_concurrency_hint = worker_concurrency_hint
        self.unit_of_work = unit_of_work

    def _available_budget(self, source_id: int, remaining_global: int) -> int:
        if remaining_global <= 0:
            return 0
        total_for_source = self.frontier_repo.count_all(source_id)
        remaining_source = max(self.max_frontier_per_source - total_for_source, 0)
        return min(remaining_source, remaining_global)

    def schedule_seeds_for_source(self, source_id: int, now: datetime | None = None, *, remaining_global: int, correlation_id: str | None = None) -> int:
        now = now or datetime.now(timezone.utc)
        source = self.sources_repo.get(source_id)
        if not source or not source.is_active:
            return 0
        available = self._available_budget(source.id, remaining_global)
        if available <= 0:
            return 0
        seeds = self.discovery_service.generate_seed_urls(source)[: self.max_seeds_per_run]
        seeds = seeds[:available]
        payload = [
            {
                "url": seed,
                "source_id": source.id,
                "task_kind": TaskKind.PAGE,
                "depth": 0,
                "priority": source.priority,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": now,
                "correlation_id": correlation_id,
            }
            for seed in seeds
        ]
        scheduled = len(payload)
        self.frontier_repo.upsert_frontier_entries(payload, now=now)
        if scheduled:
            logger.info(
                "Seeds scheduled",
                extra={"source_id": source.id, "count": scheduled, "remaining_global": remaining_global - scheduled},
            )
        return scheduled

    def schedule_recrawl_for_source(self, source: Source, now: datetime, *, remaining_global: int) -> int:
        if not source.is_active:
            return 0
        available = self._available_budget(source.id, remaining_global)
        if available <= 0:
            return 0
        policy_seconds = int(source.crawl_policy.get("default_recrawl_seconds", 43200))
        ready_at = now - timedelta(seconds=policy_seconds)
        recrawl_candidates = self.frontier_repo.list_for_recrawl(source.id, min(self.max_recrawl_per_run, available), ready_at)
        count = 0
        for entry in recrawl_candidates:
            self.frontier_repo.mark_scheduled(entry, scheduled_for=now)
            count += 1
        if count:
            logger.info(
                "Recrawl scheduled",
                extra={"source_id": source.id, "count": count, "remaining_global": remaining_global - count},
            )
        return count

    def run_scheduler_iteration(self, now: datetime | None = None, *, global_budget: int | None = None, correlation_id: str | None = None) -> dict[str, int]:
        now = now or datetime.now(timezone.utc)
        sources = self.sources_repo.list(is_active=True)
        scheduled_count = 0
        remaining_global = self.max_global_per_run if global_budget is None else min(global_budget, self.max_global_per_run)
        if self.unit_of_work:
            with self.unit_of_work.transactional():
                for source in sources:
                    if remaining_global <= 0:
                        break
                    seeds_scheduled = self.schedule_seeds_for_source(source.id, now, remaining_global=remaining_global, correlation_id=correlation_id)
                    remaining_global -= seeds_scheduled
                    scheduled_count += seeds_scheduled
                    if remaining_global <= 0:
                        break
                    recrawl_scheduled = self.schedule_recrawl_for_source(source, now, remaining_global=remaining_global)
                    remaining_global -= recrawl_scheduled
                    scheduled_count += recrawl_scheduled
        else:
            for source in sources:
                if remaining_global <= 0:
                    break
                seeds_scheduled = self.schedule_seeds_for_source(source.id, now, remaining_global=remaining_global, correlation_id=correlation_id)
                remaining_global -= seeds_scheduled
                scheduled_count += seeds_scheduled
                if remaining_global <= 0:
                    break
                recrawl_scheduled = self.schedule_recrawl_for_source(source, now, remaining_global=remaining_global)
                remaining_global -= recrawl_scheduled
                scheduled_count += recrawl_scheduled
        logger.info(
            "Scheduler iteration complete",
            extra={
                "sources": len(sources),
                "scheduled": scheduled_count,
                "remaining_global": remaining_global,
                "worker_concurrency_hint": self.worker_concurrency_hint,
            },
        )
        return {"sources": len(sources), "scheduled": scheduled_count, "remaining_global": remaining_global}

    def refresh_discovery_for_source(self, source: Source, now: datetime, *, remaining_global: int, correlation_id: str | None = None) -> int:
        if not source.is_active:
            return 0
        available = self._available_budget(source.id, remaining_global)
        if available <= 0:
            return 0
        sitemap_urls = self.discovery_service.discover_from_sitemap(source)
        html_urls = self.discovery_service.discover_from_html(source)

        discovered_with_kind: list[tuple[str, TaskKind]] = []
        discovered_with_kind.extend((url, TaskKind.SITEMAP_URLSET) for url in sitemap_urls)
        discovered_with_kind.extend((url, TaskKind.PAGE) for url in html_urls)

        seen: set[tuple[str, TaskKind]] = set()
        deduped_discovered: list[tuple[str, TaskKind]] = []
        for item in discovered_with_kind:
            if item in seen:
                continue
            seen.add(item)
            deduped_discovered.append(item)

        payload = [
            {
                "url": url,
                "source_id": source.id,
                "task_kind": task_kind,
                "depth": 1,
                "priority": source.priority,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": now,
                "correlation_id": correlation_id,
            }
            for url, task_kind in deduped_discovered[:available]
        ]
        scheduled = len(payload)
        self.frontier_repo.upsert_frontier_entries(payload, now=now)
        if scheduled:
            logger.info(
                "Periodic discovery refresh",
                extra={"source_id": source.id, "count": scheduled, "remaining_global": remaining_global - scheduled},
            )
        return scheduled

    def refresh_discovery_for_sources(self, now: datetime | None = None, *, global_budget: int | None = None, correlation_id: str | None = None) -> dict[str, int]:
        now = now or datetime.now(timezone.utc)
        sources = self.sources_repo.list(is_active=True)
        remaining_global = self.max_global_per_run if global_budget is None else min(global_budget, self.max_global_per_run)
        scheduled = 0
        if self.unit_of_work:
            with self.unit_of_work.transactional():
                for source in sources:
                    if remaining_global <= 0:
                        break
                    count = self.refresh_discovery_for_source(source, now, remaining_global=remaining_global, correlation_id=correlation_id)
                    scheduled += count
                    remaining_global -= count
        else:
            for source in sources:
                if remaining_global <= 0:
                    break
                count = self.refresh_discovery_for_source(source, now, remaining_global=remaining_global, correlation_id=correlation_id)
                scheduled += count
                remaining_global -= count
        return {"sources": len(sources), "scheduled": scheduled, "remaining_global": remaining_global}

    def force_recrawl(self, source_id: int, now: datetime, limit: int = 100, correlation_id: str | None = None) -> int:
        source = self.sources_repo.get(source_id)
        if not source:
            raise SourceNotFoundError(f"Source not found: {source_id}")
        entries = self.frontier_repo.list_for_recrawl(source_id, limit, now)
        payload = [
            {
                "url": entry.url,
                "source_id": entry.source_id,
                "task_kind": entry.task_kind,
                "depth": entry.depth,
                "priority": entry.priority,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": now,
                "correlation_id": correlation_id,
                "force_recrawl": True,
            }
            for entry in entries
        ]
        count = len(payload)
        self.frontier_repo.upsert_frontier_entries(payload, now=now)
        if count == 0:
            logger.info(
                "Force recrawl no-op: no eligible recrawl candidates",
                extra={"source_id": source_id, "limit": limit},
            )
        logger.info("Force recrawl", extra={"source_id": source_id, "count": count})
        return count

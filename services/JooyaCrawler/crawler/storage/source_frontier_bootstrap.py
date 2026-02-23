from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os

from loguru import logger

from crawler.storage.models.domain_crawl_policy_model import DomainCrawlPolicy
from crawler.storage.radar_queue_manager import (
    DEFAULT_SITEMAP_PRIORITY,
    TASK_KIND_PAGE,
    TASK_KIND_SITEMAP_INDEX,
    RadarQueueManager,
)
from crawler.utils.url_utils import get_domain, normalize_url


@dataclass
class SourceBootstrapReport:
    total_sources: int = 0
    sources_with_sitemap: int = 0
    enqueued: int = 0
    failed: int = 0


class SourceFrontierBootstrapper:
    def __init__(self, queue: RadarQueueManager, *, sitemap_recrawl_seconds: int | None = None) -> None:
        self.queue = queue
        env_value = os.getenv("SITEMAP_RECRAWL_SECONDS")
        if sitemap_recrawl_seconds is not None:
            self.sitemap_recrawl_seconds = sitemap_recrawl_seconds
        elif env_value:
            try:
                self.sitemap_recrawl_seconds = max(0, int(env_value))
            except ValueError:
                logger.warning("Invalid SITEMAP_RECRAWL_SECONDS='{}'; defaulting to 21600", env_value)
                self.sitemap_recrawl_seconds = 21_600
        else:
            self.sitemap_recrawl_seconds = 21_600

    async def enqueue_active_source_seeds(self) -> SourceBootstrapReport:
        report = SourceBootstrapReport()

        if not self.queue.pool:
            logger.warning("Skipping source bootstrap because queue pool is not initialized")
            return report

        async with self.queue.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, seed_url, sitemap_url
                FROM sources
                WHERE is_active = TRUE
                """
            )

        report.total_sources = len(rows)

        for source in rows:
            source_id = source["id"]
            seed_url = source["seed_url"]
            sitemap_url = source["sitemap_url"]

            task_kind = TASK_KIND_PAGE
            candidate_url = seed_url
            schedule_for = None
            priority = 0

            if sitemap_url:
                report.sources_with_sitemap += 1
                task_kind = TASK_KIND_SITEMAP_INDEX
                candidate_url = sitemap_url
                priority = DEFAULT_SITEMAP_PRIORITY
                schedule_for = self._resolve_sitemap_schedule_for_bootstrap(initial_seed=True)

            normalized = normalize_url(candidate_url, candidate_url)
            if not normalized:
                report.failed += 1
                logger.warning("Skipping source {} due to invalid URL: {}", source_id, candidate_url)
                continue

            if not self._passes_domain_policy(seed_url=seed_url, candidate_url=normalized):
                report.failed += 1
                logger.warning(
                    "Skipping source {} because seed/sitemap domains violate policy (seed={}, candidate={})",
                    source_id,
                    seed_url,
                    normalized,
                )
                continue

            domain_policy_ok, schedule_for = await self._apply_domain_policy(normalized, schedule_for)
            if not domain_policy_ok:
                report.failed += 1
                logger.warning("Skipping source {} due to disabled domain crawl policy", source_id)
                continue

            await self.queue.enqueue_url(
                normalized,
                source_id=source_id,
                depth=0,
                priority=priority,
                task_kind=task_kind,
                scheduled_for=schedule_for,
            )
            report.enqueued += 1

        logger.info(
            "Source bootstrap report: total_sources={}, sitemap_sources={}, enqueued={}, failed={}",
            report.total_sources,
            report.sources_with_sitemap,
            report.enqueued,
            report.failed,
        )
        return report

    def _resolve_sitemap_schedule_for_bootstrap(self, *, initial_seed: bool) -> datetime | None:
        if initial_seed:
            return None
        return datetime.now(timezone.utc) + timedelta(seconds=self.sitemap_recrawl_seconds)

    async def _apply_domain_policy(
        self,
        url: str,
        schedule_for: datetime | None,
    ) -> tuple[bool, datetime | None]:
        domain = get_domain(url)
        if not domain:
            return False, schedule_for

        try:
            policy = await DomainCrawlPolicy.get_or_none(domain=domain)
        except Exception:
            logger.debug("Domain policy storage not initialized; skipping bootstrap policy checks")
            return True, schedule_for

        if policy is None:
            return True, schedule_for

        if policy.daily_limit <= 0:
            return False, schedule_for

        if policy.next_allowed_at is None:
            return True, schedule_for

        if schedule_for is None:
            return True, policy.next_allowed_at

        return True, max(schedule_for, policy.next_allowed_at)

    @staticmethod
    def _passes_domain_policy(*, seed_url: str, candidate_url: str) -> bool:
        seed_domain = get_domain(seed_url)
        candidate_domain = get_domain(candidate_url)
        if not seed_domain or not candidate_domain:
            return False
        return seed_domain == candidate_domain

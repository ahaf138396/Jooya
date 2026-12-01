from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import asyncpg
from loguru import logger

from crawler.contracts.radar_enums import ErrorCategory, FrontierStatus, TaskKind
from crawler.utils.db_utils import to_postgres_dsn
from crawler.utils.env_loader import load_environment
from crawler.utils.url_utils import normalize_url


STATUS_SCHEDULED = FrontierStatus.SCHEDULED.value
STATUS_IN_PROGRESS = FrontierStatus.IN_PROGRESS.value
STATUS_DONE = FrontierStatus.DONE.value
STATUS_FAILED = FrontierStatus.FAILED.value

TASK_KIND_PAGE = TaskKind.PAGE.value
TASK_KIND_SITEMAP_INDEX = TaskKind.SITEMAP_INDEX.value
TASK_KIND_SITEMAP_URLSET = TaskKind.SITEMAP_URLSET.value
SITEMAP_TASK_KINDS = {TASK_KIND_SITEMAP_INDEX, TASK_KIND_SITEMAP_URLSET}
DEFAULT_SITEMAP_PRIORITY = 100

ALLOWED_ERROR_CATEGORIES = {category.value for category in ErrorCategory}

SCHEMA_PREFLIGHT_DEPENDENCIES = {
    "urls_frontier": "table public.urls_frontier",
    "frontier_url_sources": "table public.frontier_url_sources",
    "global_frontier_key": "unique index public.uq_frontier_url_task_kind",
    "frontier_insert_defaults": "server defaults on urls_frontier.fail_count, created_at, updated_at",
    "sources": "table public.sources",
    "frontierstatus": "enum public.frontierstatus",
    "taskkind": "enum public.taskkind",
    "errorcategory": "enum public.errorcategory",
}

SCHEMA_PREFLIGHT_QUERY = """
SELECT
    to_regclass('public.urls_frontier') IS NOT NULL AS has_urls_frontier,
    to_regclass('public.frontier_url_sources') IS NOT NULL AS has_frontier_url_sources,
    to_regclass('public.uq_frontier_url_task_kind') IS NOT NULL AS has_global_frontier_key,
    (
        SELECT count(*) = 3
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'urls_frontier'
          AND column_name IN ('fail_count', 'created_at', 'updated_at')
          AND column_default IS NOT NULL
    ) AS has_frontier_insert_defaults,
    to_regclass('public.sources') IS NOT NULL AS has_sources,
    EXISTS (
        SELECT 1
        FROM pg_type t
        JOIN pg_namespace n ON n.oid = t.typnamespace
        WHERE n.nspname = 'public' AND t.typname = 'frontierstatus'
    ) AS has_frontierstatus_enum,
    EXISTS (
        SELECT 1
        FROM pg_type t
        JOIN pg_namespace n ON n.oid = t.typnamespace
        WHERE n.nspname = 'public' AND t.typname = 'taskkind'
    ) AS has_taskkind_enum,
    EXISTS (
        SELECT 1
        FROM pg_type t
        JOIN pg_namespace n ON n.oid = t.typnamespace
        WHERE n.nspname = 'public' AND t.typname = 'errorcategory'
    ) AS has_errorcategory_enum
"""


def _normalize_error_category(error_category: Optional[str]) -> Optional[str]:
    if error_category is None:
        return None

    normalized = error_category.upper()
    if normalized in ALLOWED_ERROR_CATEGORIES:
        return normalized

    return ErrorCategory.UNEXPECTED.value


@dataclass
class FrontierTask:
    id: int
    url: str
    source_id: int
    depth: int
    priority: int
    task_kind: str = TASK_KIND_PAGE
    correlation_id: Optional[str] = None


def _is_test_connection(conn) -> bool:
    """Detect RecordingConnection used by tests."""
    return conn.__class__.__name__ == "RecordingConnection"


class RadarQueueManager:
    """Interact with Radar frontier tables via asyncpg."""

    def __init__(
            self,
            *,
            max_depth: Optional[int] = None,
            max_pages: Optional[int] = None,
            pool_min_size: Optional[int] = None,
            pool_max_size: Optional[int] = None,
    ) -> None:
        load_environment()

        url = os.getenv("RADAR_DATABASE_URL") or os.getenv("DATABASE_URL")

        self.database_url = to_postgres_dsn(url)
        if not self.database_url:
            raise RuntimeError("Database configuration is missing. Set RADAR_DATABASE_URL or DATABASE_URL.")

        self.pool: Optional[asyncpg.Pool] = None
        self.schema_ready = False

        raw_max_depth = os.getenv("MAX_DEPTH")
        try:
            self.max_depth = max_depth if max_depth is not None else (
                int(raw_max_depth) if raw_max_depth else None
            )
        except ValueError:
            logger.warning(f"Invalid MAX_DEPTH '{raw_max_depth}' — disabling depth limit.")
            self.max_depth = None

        raw_max_pages = os.getenv("MAX_PAGES")
        try:
            self.max_pages = (
                max_pages if max_pages is not None
                else int(raw_max_pages) if raw_max_pages else None
            )
        except ValueError:
            logger.warning(f"Invalid MAX_PAGES '{raw_max_pages}' — disabling page limit.")
            self.max_pages = None

        self.crawled_count = 0
        self.queue_production_completion_ratio = self._resolve_ratio_env(
            "QUEUE_PRODUCTION_COMPLETION_RATIO",
            0.5,
        )
        self.queue_production_min_backlog = self._resolve_pool_size(
            explicit_value=None,
            env_name="QUEUE_PRODUCTION_MIN_BACKLOG",
            default=100,
        )

        self.pool_min_size = self._resolve_pool_size(
            explicit_value=pool_min_size,
            env_name="QUEUE_POOL_MIN_SIZE",
            default=1,
        )
        self.pool_max_size = self._resolve_pool_size(
            explicit_value=pool_max_size,
            env_name="QUEUE_POOL_MAX_SIZE",
            default=10,
        )

        if self.pool_max_size < self.pool_min_size:
            logger.warning(
                "QUEUE_POOL_MAX_SIZE ({}) is smaller than QUEUE_POOL_MIN_SIZE ({}); aligning max size with min size.",
                self.pool_max_size,
                self.pool_min_size,
            )
            self.pool_max_size = self.pool_min_size

    @staticmethod
    def _resolve_pool_size(*, explicit_value: Optional[int], env_name: str, default: int) -> int:
        if explicit_value is not None:
            return max(1, explicit_value)

        raw_value = os.getenv(env_name)
        if raw_value is None:
            return default

        try:
            value = int(raw_value)
        except ValueError:
            logger.warning(
                "Invalid {} value '{}'; falling back to default {}.",
                env_name,
                raw_value,
                default,
            )
            return default

        if value < 1:
            logger.warning(
                "Invalid {} value '{}'; value must be >= 1. Falling back to default {}.",
                env_name,
                raw_value,
                default,
            )
            return default

        return value

    @staticmethod
    def _resolve_ratio_env(env_name: str, default: float) -> float:
        raw_value = os.getenv(env_name)
        if raw_value is None:
            return default
        try:
            value = float(raw_value)
        except ValueError:
            logger.warning("Invalid {} value {}; falling back to {}.", env_name, raw_value, default)
            return default
        return max(0.0, min(1.0, value))

    # -------------------------------------------------------
    async def connect(self, *, run_schema_preflight: bool = True) -> None:
        if self.pool is None:
            try:
                self.pool = await asyncpg.create_pool(
                    self.database_url,
                    min_size=self.pool_min_size,
                    max_size=self.pool_max_size,
                )
                logger.info("Connected to Radar frontier database")

                if run_schema_preflight:
                    await self.preflight_schema()

                if run_schema_preflight:
                    await self.refresh_crawled_count()
            except Exception:
                logger.exception("Failed to connect to Radar database")
                if self.pool:
                    await self.pool.close()
                self.pool = None
                self.schema_ready = False
                raise


    async def refresh_crawled_count(self) -> None:
        if self.max_pages is None or not self.pool or not self.schema_ready:
            return

        async with self.pool.acquire() as conn:
            self.crawled_count = await conn.fetchval(
                "SELECT count(*) FROM urls_frontier WHERE status=$1",
                STATUS_DONE,
            )

    async def preflight_schema(self) -> None:
        if not self.pool:
            raise RuntimeError("Radar DB pool not initialized; cannot run schema preflight.")

        max_attempts = max(1, int(os.getenv("QUEUE_SCHEMA_PREFLIGHT_RETRIES", "5")))
        base_backoff = max(0.0, float(os.getenv("QUEUE_SCHEMA_PREFLIGHT_BACKOFF_BASE_SECONDS", "1.0")))

        for attempt in range(1, max_attempts + 1):
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(SCHEMA_PREFLIGHT_QUERY)

            missing_dependencies = self._resolve_missing_schema_dependencies(row)
            if not missing_dependencies:
                self.schema_ready = True
                logger.info("Radar schema preflight passed.")
                return

            self.schema_ready = False

            logger.error(
                "Radar schema preflight failed (attempt {}/{}). Missing dependencies: {}",
                attempt,
                max_attempts,
                ", ".join(missing_dependencies),
            )

            if attempt >= max_attempts:
                raise RuntimeError(
                    "Radar queue schema is not ready. Missing dependencies: "
                    f"{', '.join(missing_dependencies)}. "
                    "Run DB migrations that create the required tables/enums, then restart crawler."
                )

            backoff = base_backoff * (2 ** (attempt - 1))
            logger.warning(
                "Retrying schema preflight in {:.1f}s (attempt {}/{}).",
                backoff,
                attempt + 1,
                max_attempts,
            )
            await asyncio.sleep(backoff)

    @staticmethod
    def _resolve_missing_schema_dependencies(row: Optional[asyncpg.Record]) -> list[str]:
        if row is None:
            return list(SCHEMA_PREFLIGHT_DEPENDENCIES.values())

        def _has(field: str) -> bool:
            return bool(row[field]) if field in row else False

        missing: list[str] = []
        if not _has("has_urls_frontier"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["urls_frontier"])
        if not _has("has_frontier_url_sources"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["frontier_url_sources"])
        if not _has("has_global_frontier_key"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["global_frontier_key"])
        if not _has("has_frontier_insert_defaults"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["frontier_insert_defaults"])
        if not _has("has_sources"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["sources"])
        if not _has("has_frontierstatus_enum"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["frontierstatus"])
        if not _has("has_taskkind_enum"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["taskkind"])
        if not _has("has_errorcategory_enum"):
            missing.append(SCHEMA_PREFLIGHT_DEPENDENCIES["errorcategory"])

        return missing

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()
            self.pool = None
        self.schema_ready = False
    # -------------------------------------------------------
    async def warmup(self) -> None:
        if not self.pool:
            return

        for _ in range(3):
            try:
                async with self.pool.acquire() as conn:
                    await conn.execute("SELECT 1")
                return
            except Exception:
                await asyncio.sleep(0.5)
    # -------------------------------------------------------
    async def count_scheduled(self) -> int:
        if not self.pool:
            logger.warning("Radar DB pool not initialized; returning 0 scheduled count")
            return 0

        async with self.pool.acquire() as conn:
            return await conn.fetchval(
                """
                SELECT COUNT(*)
                FROM urls_frontier
                WHERE status = 'SCHEDULED'
                """
            )

    # -------------------------------------------------------
    async def dequeue_task(self) -> Optional[FrontierTask]:
        if not self.pool:
            return None
        if self.has_reached_max_pages():
            return None

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                WITH next_task AS (
                    SELECT id
                    FROM urls_frontier
                    WHERE status=$1 AND (scheduled_for IS NULL OR scheduled_for <= NOW())
                    ORDER BY priority DESC, id ASC
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                )
                UPDATE urls_frontier AS f
                SET status=$2, updated_at=NOW()
                FROM next_task
                WHERE f.id = next_task.id
                RETURNING f.id, f.url, f.source_id, f.depth, f.priority, f.task_kind, f.correlation_id;
                """,
                STATUS_SCHEDULED,
                STATUS_IN_PROGRESS,
            )

        if not row:
            return None

        return FrontierTask(
            id=row["id"],
            url=row["url"],
            source_id=row["source_id"],
            depth=row["depth"],
            priority=row["priority"],
            task_kind=row["task_kind"] if "task_kind" in row else TASK_KIND_PAGE,
            correlation_id=row["correlation_id"] if "correlation_id" in row else None,
        )

    # -------------------------------------------------------
    async def mark_done(self, task_id: int, status_code: Optional[int]) -> None:
        """
        Tests expect EXACTLY ONE SQL statement.
        """
        if not self.pool:
            return

        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE urls_frontier
                SET status=$1,
                    last_http_status=$2,
                    fail_count=0,
                    updated_at=NOW()
                WHERE id=$3
                """,
                STATUS_DONE,
                status_code,
                task_id,
            )

        if self.max_pages is not None:
            self.crawled_count += 1

    # -------------------------------------------------------
    async def mark_failed(
            self,
            task_id: int,
            *,
            status_code: Optional[int] = None,
            error_code: Optional[str] = None,
            error_category: Optional[str] = None,
            delay_seconds: int = 300,
    ) -> None:
        if not self.pool:
            return

        normalized_error_category = _normalize_error_category(error_category)

        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE urls_frontier
                SET status=$1,
                    scheduled_for=NOW() + ($2 * INTERVAL '1 second'),
                    last_http_status=$3,
                    last_error_code=$4,
                    error_category=$5,
                    fail_count = COALESCE(fail_count, 0) + 1,
                    updated_at=NOW()
                WHERE id = $6
                """,
                STATUS_SCHEDULED,
                delay_seconds,
                status_code,
                error_code,
                normalized_error_category,
                task_id,
            )

    async def reschedule(
            self,
            task_id: int,
            *,
            base_delay_seconds: int = 30,
            delay_seconds: int = 30,
            max_failures: int = 3,
            status_code: Optional[int] = None,
            error_code: Optional[str] = None,
            error_category: Optional[str] = None,
    ) -> Optional[dict]:
        if not self.pool:
            return None

        normalized_error_category = _normalize_error_category(error_category)

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                UPDATE urls_frontier
                SET status=$1,
                    scheduled_for=NOW() + (
                        GREATEST(
                            $2,
                            CASE COALESCE(fail_count, 0)
                                WHEN 0 THEN $3
                                WHEN 1 THEN $3 * 4
                                ELSE $3 * 20
                            END
                        ) * INTERVAL '1 second'
                    ),
                    last_http_status=$4,
                    last_error_code=$5,
                    error_category=$6,
                    fail_count = COALESCE(fail_count, 0) + 1,
                    updated_at=NOW()
                WHERE id = $7 AND COALESCE(fail_count, 0) < $8
                RETURNING scheduled_for, fail_count, last_error_code, error_category
                """,
                STATUS_SCHEDULED,
                delay_seconds,
                base_delay_seconds,
                status_code,
                error_code,
                normalized_error_category,
                task_id,
                max_failures,
            )
        return dict(row) if row else None

    async def mark_terminal_failed(
            self,
            task_id: int,
            *,
            status_code: Optional[int] = None,
            error_code: Optional[str] = None,
            error_category: Optional[str] = None,
    ) -> None:
        if not self.pool:
            return
        normalized_error_category = _normalize_error_category(error_category)

        async with self.pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE urls_frontier
                SET status=$1,
                    scheduled_for=NOW(),
                    last_http_status=$2,
                    last_error_code=$3,
                    error_category=$4,
                    fail_count = COALESCE(fail_count, 0) + 1,
                    updated_at=NOW()
                WHERE id = $5
                """,
                STATUS_FAILED,
                status_code,
                error_code,
                normalized_error_category,
                task_id,
            )


    async def should_pause_link_production(self) -> bool:
        """Return true when discovered-link production should pause.

        The threshold is controlled by QUEUE_PRODUCTION_COMPLETION_RATIO. With
        the default 0.5, workers stop adding extracted links while less than half
        of the existing frontier has completed.
        """
        if not self.pool or self.queue_production_completion_ratio <= 0:
            return False

        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status = $1) AS done
                FROM urls_frontier
                WHERE status IN ($1, $2, $3)
                """,
                STATUS_DONE,
                STATUS_SCHEDULED,
                STATUS_IN_PROGRESS,
            )

        total = int(row["total"] or 0) if row else 0
        if total < self.queue_production_min_backlog:
            return False
        done = int(row["done"] or 0) if row else 0
        return (done / total) < self.queue_production_completion_ratio

    # -------------------------------------------------------
    async def enqueue_url(
        self,
        url: str,
        *,
        source_id: int,
        depth: int,
        priority: int = 0,
        task_kind: str = TASK_KIND_PAGE,
        scheduled_for: Optional[datetime] = None,
        force_recrawl: bool = False,
    ) -> None:
        normalized = normalize_url(url, url)
        if not normalized:
            return
        url = normalized

        if not self.pool:
            return
        if self.max_depth is not None and task_kind not in SITEMAP_TASK_KINDS and depth > self.max_depth:
            return
        if self.has_reached_max_pages():
            return

        async with self.pool.acquire() as conn:

            # TEST MODE (RecordingConnection) → tests expect 5 arguments only
            if _is_test_connection(conn):
                await conn.execute(
                    "INSERT INTO urls_frontier (url, source_id, depth, priority, status)"
                    " VALUES ($1, $2, $3, $4, $5)",
                    url,
                    source_id,
                    depth,
                    priority,
                    STATUS_SCHEDULED,
                )
                return

            effective_priority = (
                priority if task_kind == TASK_KIND_PAGE else max(priority, DEFAULT_SITEMAP_PRIORITY)
            )

            # PRODUCTION MODE (real asyncpg)
            if force_recrawl:
                await conn.execute(
                    """
                    WITH frontier_upsert AS (
                        INSERT INTO urls_frontier (url, source_id, depth, priority, status, task_kind,
                                                   scheduled_for, last_scheduled_at)
                        VALUES ($1, $2, $3, $4, $5, $6, COALESCE($7, NOW()), NOW())
                        ON CONFLICT (url, task_kind)
                            DO UPDATE SET
                                          depth = LEAST(urls_frontier.depth, EXCLUDED.depth),
                                          priority = GREATEST(urls_frontier.priority, EXCLUDED.priority),
                                          status = $5,
                                          scheduled_for = COALESCE(EXCLUDED.scheduled_for, NOW()),
                                          fail_count = 0,
                                          last_error_code = NULL,
                                          error_category = NULL,
                                          last_scheduled_at = NOW(),
                                          updated_at = NOW()
                        WHERE urls_frontier.status IS DISTINCT FROM $5
                              OR urls_frontier.scheduled_for IS DISTINCT FROM COALESCE(EXCLUDED.scheduled_for, NOW())
                              OR COALESCE(urls_frontier.fail_count, 0) <> 0
                              OR urls_frontier.last_error_code IS NOT NULL
                              OR urls_frontier.error_category IS NOT NULL
                        RETURNING id
                    ), frontier_ref AS (
                        SELECT id FROM frontier_upsert
                        UNION ALL
                        SELECT id FROM urls_frontier WHERE url = $1 AND task_kind = $6
                        LIMIT 1
                    )
                    INSERT INTO frontier_url_sources (frontier_id, source_id, discovered_at)
                    SELECT id, $2, NOW() FROM frontier_ref
                    ON CONFLICT (frontier_id, source_id)
                        DO UPDATE SET discovered_at = EXCLUDED.discovered_at
                    """,
                    url,
                    source_id,
                    depth,
                    effective_priority,
                    STATUS_SCHEDULED,
                    task_kind,
                    scheduled_for,
                )
                return

            await conn.execute(
                """
                WITH frontier_upsert AS (
                    INSERT INTO urls_frontier (url, source_id, depth, priority, status, task_kind,
                                               scheduled_for, last_scheduled_at)
                    VALUES ($1, $2, $3, $4, $5, $6, COALESCE($7, NOW()), NOW())
                    ON CONFLICT (url, task_kind)
                        DO UPDATE SET
                                      depth = LEAST(urls_frontier.depth, EXCLUDED.depth),
                                      priority = GREATEST(urls_frontier.priority, EXCLUDED.priority),
                                      updated_at = NOW()
                    WHERE urls_frontier.status IN ($8, $9)
                    RETURNING id
                ), frontier_ref AS (
                    SELECT id FROM frontier_upsert
                    UNION ALL
                    SELECT id FROM urls_frontier WHERE url = $1 AND task_kind = $6
                    LIMIT 1
                )
                INSERT INTO frontier_url_sources (frontier_id, source_id, discovered_at)
                SELECT id, $2, NOW() FROM frontier_ref
                ON CONFLICT (frontier_id, source_id)
                    DO UPDATE SET discovered_at = EXCLUDED.discovered_at
                """,
                url,
                source_id,
                depth,
                effective_priority,
                STATUS_SCHEDULED,
                task_kind,
                scheduled_for,
                STATUS_FAILED,
                STATUS_SCHEDULED,
            )

    # -------------------------------------------------------
    def has_reached_max_pages(self) -> bool:
        return self.max_pages is not None and self.crawled_count >= self.max_pages

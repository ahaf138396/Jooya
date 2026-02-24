#crawler/main.py

import asyncio
import os
import signal
import sys
from loguru import logger

# -------------------------------
# UVLOOP (اگر نصب بود فعال می‌کنیم)
# -------------------------------
try:
    import uvloop
    uvloop.install()
except ImportError:
    logger.warning("uvloop not available, using default asyncio loop.")

# -------------------------------
# INTERNAL IMPORTS
# -------------------------------
from crawler.monitoring.metrics_server import start_metrics_server, QUEUE_PENDING
from crawler.storage.postgres.postgres_init import init_postgres
from crawler.storage.mongo.mongo_storage_manager import MongoStorageManager
from tortoise import Tortoise

from crawler.storage.radar_queue_manager import RadarQueueManager
from crawler.storage.source_frontier_bootstrap import SourceFrontierBootstrapper
from crawler.utils.config_loader import load_config
from crawler.utils.env_loader import load_environment
from crawler.worker import Worker, shutdown_process_pool


# -------------------------------
# QUEUE METRIC MONITOR TASK
# -------------------------------
async def monitor_queue_size(queue: RadarQueueManager):
    failure_count = 0
    reconnect_attempts = 0

    while True:
        try:
            count = await queue.count_scheduled()
            QUEUE_PENDING.set(count)
            failure_count = 0
            reconnect_attempts = 0
        except Exception:
            failure_count += 1
            logger.exception("Queue monitor error")

            if failure_count >= 5:
                logger.error("Queue monitor unhealthy; attempting reconnect")
                await queue.close()
                try:
                    await queue.connect()
                except Exception:
                    logger.exception("Queue monitor reconnect failed")
                    return
                reconnect_attempts += 1
                failure_count = 0

                if queue.pool is None or reconnect_attempts >= 2:
                    logger.error("Queue monitor disabled after repeated failures")
                    return

        await asyncio.sleep(2)


# -------------------------------
# MAIN APPLICATION
# -------------------------------
async def main() -> None:

    logger.info("Starting crawler system...")

    load_environment()
    config = load_config()

    metrics_runner = None
    metrics_site = None

    # ---- PostgreSQL ----
    await init_postgres()
    max_depth_env = os.getenv("MAX_DEPTH") or config.max_depth
    max_depth = None
    if max_depth_env is not None:
        try:
            max_depth = int(max_depth_env)
            logger.info(f"Max crawl depth set to {max_depth}")
        except ValueError:
            logger.warning(
                f"Ignoring invalid MAX_DEPTH value '{max_depth_env}'; proceeding without limit."
            )

    max_pages_env = os.getenv("MAX_PAGES") or config.max_pages
    max_pages = None
    if max_pages_env is not None:
        try:
            max_pages = int(max_pages_env)
            logger.info(f"Max pages limit set to {max_pages}")
        except ValueError:
            logger.warning(
                f"Ignoring invalid MAX_PAGES value '{max_pages_env}'; proceeding without limit."
            )

    queue = RadarQueueManager(
        max_depth=max_depth,
        max_pages=max_pages,
        pool_min_size=config.queue_pool_min_size,
        pool_max_size=config.queue_pool_max_size,
    )

    max_connect_attempts = int(os.getenv("QUEUE_CONNECT_RETRIES", 3))
    base_backoff_seconds = float(os.getenv("QUEUE_CONNECT_BACKOFF_BASE_SECONDS", 1.0))

    for attempt in range(1, max_connect_attempts + 1):
        try:
            await queue.connect()
            break
        except Exception:
            logger.exception(
                "Failed to connect to queue (attempt {}/{})",
                attempt,
                max_connect_attempts,
            )
            if attempt >= max_connect_attempts:
                logger.error("Queue connection failed after retries; shutting down.")
                raise SystemExit(1)

            backoff = base_backoff_seconds * (2 ** (attempt - 1))
            logger.warning("Retrying queue connection in {:.1f}s", backoff)
            await asyncio.sleep(backoff)

    await queue.warmup()

    # Startup gate: workers should only launch when frontier schema is fully ready.
    await queue.preflight_schema()

    source_bootstrapper = SourceFrontierBootstrapper(queue)
    await source_bootstrapper.enqueue_active_source_seeds()

    # ---- MongoDB ----
    mongo_uri = os.getenv("MONGO_URI") or os.getenv("MONGO_URL") or config.mongo_url
    mongo_db = os.getenv("MONGO_DB") or config.mongo_db
    max_html_bytes_env = os.getenv("MAX_SAVED_HTML_BYTES")
    max_html_bytes = parse_max_saved_html_bytes(max_html_bytes_env)

    mongo = MongoStorageManager(
        mongo_uri,
        db_name=mongo_db,
        max_html_bytes=max_html_bytes,
    )
    await mongo.connect()

    # ---- Worker Pool ----
    worker_count = resolve_worker_count(
        workers_env=os.getenv("WORKERS"),
        config_workers=config.crawler_workers,
    )
    validate_worker_pool_ratio(worker_count=worker_count, pool_max_size=queue.pool_max_size)

    worker_tasks = [asyncio.create_task(Worker(queue, mongo, i).run()) for i in range(worker_count)]

    # ---- Metrics Server ----
    metrics_runner, metrics_site = await start_metrics_server(port=8000)

    # ---- Queue Metric Monitor ----
    monitor_task = asyncio.create_task(monitor_queue_size(queue))

    shutdown_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    configure_signal_handlers(loop=loop, shutdown_event=shutdown_event)

    logger.info("Crawler system started successfully.")

    try:
        await shutdown_event.wait()
    except asyncio.CancelledError:
        pass
    finally:
        monitor_task.cancel()
        for task in worker_tasks:
            task.cancel()

        await asyncio.gather(monitor_task, *worker_tasks, return_exceptions=True)

        if metrics_runner is not None:
            await metrics_runner.shutdown()
            await metrics_runner.cleanup()

        await queue.close()
        await mongo.close()
        await Tortoise.close_connections()
        shutdown_process_pool()


def configure_signal_handlers(
    *,
    loop: asyncio.AbstractEventLoop,
    shutdown_event: asyncio.Event,
) -> None:
    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, shutdown_event.set)
    except NotImplementedError:
        logger.warning(
            "Async signal handling is limited on this platform; using sync signal fallback."
        )

        def _sync_shutdown_handler(*_: object) -> None:
            shutdown_event.set()

        signal.signal(signal.SIGINT, _sync_shutdown_handler)


def parse_max_saved_html_bytes(max_html_bytes_env: str | None, default: int = 500_000) -> int:
    if max_html_bytes_env is None:
        return default

    try:
        return int(max_html_bytes_env)
    except ValueError:
        logger.warning(
            f"Ignoring invalid MAX_SAVED_HTML_BYTES value '{max_html_bytes_env}'; "
            f"falling back to default {default} bytes."
        )
        return default


def resolve_worker_count(
    workers_env: str | None,
    config_workers: int | None,
    fallback: int = 5,
) -> int:
    if workers_env is not None:
        try:
            env_workers = int(workers_env)
            if env_workers >= 1:
                return env_workers

            logger.warning(
                f"Ignoring invalid WORKERS value '{workers_env}'; value must be >= 1."
            )
        except ValueError:
            logger.warning(
                f"Ignoring invalid WORKERS value '{workers_env}'; value must be an integer."
            )

    if isinstance(config_workers, int) and config_workers >= 1:
        return config_workers

    logger.warning(
        f"Ignoring invalid config.crawler_workers value '{config_workers}'; "
        f"falling back to default {fallback}."
    )

    return max(1, fallback)


def validate_worker_pool_ratio(
    *,
    worker_count: int,
    pool_max_size: int,
    warning_ratio: float = 2.0,
    error_ratio: float = 3.0,
) -> None:
    if pool_max_size < 1:
        logger.warning(
            "Invalid pool_max_size={} for worker ratio check; skipping validation.",
            pool_max_size,
        )
        return

    ratio = worker_count / pool_max_size

    if ratio > error_ratio:
        logger.error(
            "Startup aborted: WORKERS ({}) is {:.2f}x of QUEUE_POOL_MAX_SIZE ({}), above allowed {:.2f}x.",
            worker_count,
            ratio,
            pool_max_size,
            error_ratio,
        )
        raise SystemExit(1)

    if ratio > warning_ratio:
        logger.warning(
            "High worker-to-queue-pool ratio detected: WORKERS ({}) is {:.2f}x of QUEUE_POOL_MAX_SIZE ({}).",
            worker_count,
            ratio,
            pool_max_size,
        )



# -------------------------------
# ENTRYPOINT
# -------------------------------
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except SystemExit as exc:
        sys.exit(exc.code)

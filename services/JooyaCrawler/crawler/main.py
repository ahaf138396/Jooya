#crawler/main.py

import asyncio
import os
import signal
import sys
import time
from dataclasses import dataclass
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
from crawler.monitoring.metrics_server import (
    start_metrics_server,
    QUEUE_PENDING,
    LATENCY_P95,
    STARTUP_MODE,
    SCHEMA_READY,
    DEGRADED_DURATION_SECONDS,
)
from crawler.storage.postgres.postgres_init import init_postgres
from crawler.storage.mongo.mongo_storage_manager import MongoStorageManager
from tortoise import Tortoise

from crawler.storage.radar_queue_manager import RadarQueueManager
from crawler.storage.source_frontier_bootstrap import SourceFrontierBootstrapper
from crawler.utils.config_loader import load_config
from crawler.utils.env_loader import load_environment
from crawler.worker import Worker, shutdown_process_pool




@dataclass(frozen=True)
class WorkerSupervisorConfig:
    min_workers: int
    max_workers: int
    check_interval_seconds: float
    scale_cooldown_seconds: float
    lag_scale_up_threshold: int
    lag_scale_down_threshold: int
    latency_scale_up_threshold: float
    latency_scale_down_threshold: float


STARTUP_MODE_STRICT = "strict"
STARTUP_MODE_DEGRADED = "degraded"
ALLOWED_STARTUP_MODES = {STARTUP_MODE_STRICT, STARTUP_MODE_DEGRADED}


@dataclass
class StartupState:
    startup_mode: str
    schema_ready: bool = False
    degraded_started_at: float | None = None
    degraded_ended_at: float | None = None
    workers_started: bool = False

    def degraded_duration_seconds(self) -> float:
        if self.degraded_started_at is None:
            return 0.0
        end_time = self.degraded_ended_at or time.monotonic()
        return max(0.0, end_time - self.degraded_started_at)


class WorkerPoolController:
    def __init__(self, queue: RadarQueueManager, mongo: MongoStorageManager, *, initial_workers: int) -> None:
        self.queue = queue
        self.mongo = mongo
        self._next_worker_id = 0
        self._workers: dict[int, asyncio.Task] = {}
        self._last_scale_change = 0.0
        self._lock = asyncio.Lock()
        self._initial_workers = initial_workers

    @property
    def count(self) -> int:
        return len(self._workers)

    async def start(self) -> None:
        await self.scale_to(self._initial_workers, reason="startup")

    async def stop_all(self) -> None:
        await self.scale_to(0, reason="shutdown", force=True)

    async def scale_to(self, target: int, *, reason: str, force: bool = False) -> None:
        async with self._lock:
            current = self.count
            if target == current:
                return

            if target > current:
                for _ in range(target - current):
                    worker_id = self._next_worker_id
                    self._next_worker_id += 1
                    task = asyncio.create_task(Worker(self.queue, self.mongo, worker_id).run())
                    self._workers[worker_id] = task
                logger.bind(event="worker_scale", action="up", reason=reason).info(
                    "Scaled worker pool up",
                    previous_workers=current,
                    target_workers=target,
                    active_workers=self.count,
                )
            else:
                removable_ids = sorted(self._workers.keys(), reverse=True)[: current - target]
                tasks_to_cancel = []
                for worker_id in removable_ids:
                    task = self._workers.pop(worker_id)
                    task.cancel()
                    tasks_to_cancel.append(task)

                await asyncio.gather(*tasks_to_cancel, return_exceptions=True)
                logger.bind(event="worker_scale", action="down", reason=reason).info(
                    "Scaled worker pool down",
                    previous_workers=current,
                    target_workers=target,
                    active_workers=self.count,
                )

            if not force:
                self._last_scale_change = time.monotonic()

    def in_cooldown(self, cooldown_seconds: float) -> bool:
        if self._last_scale_change == 0.0:
            return False
        return (time.monotonic() - self._last_scale_change) < cooldown_seconds


def load_worker_supervisor_config(*, default_workers: int) -> WorkerSupervisorConfig:
    min_workers = max(1, int(os.getenv("MIN_WORKERS", default_workers)))
    max_workers = max(min_workers, int(os.getenv("MAX_WORKERS", max(default_workers, min_workers))))
    return WorkerSupervisorConfig(
        min_workers=min_workers,
        max_workers=max_workers,
        check_interval_seconds=float(os.getenv("SCALE_CHECK_INTERVAL_SECONDS", "5")),
        scale_cooldown_seconds=float(os.getenv("SCALE_COOLDOWN_SECONDS", "20")),
        lag_scale_up_threshold=int(os.getenv("LAG_SCALE_UP_THRESHOLD", "200")),
        lag_scale_down_threshold=int(os.getenv("LAG_SCALE_DOWN_THRESHOLD", "20")),
        latency_scale_up_threshold=float(os.getenv("LATENCY_SCALE_UP_THRESHOLD", "1.2")),
        latency_scale_down_threshold=float(os.getenv("LATENCY_SCALE_DOWN_THRESHOLD", "2.5")),
    )


def resolve_startup_mode(config: object) -> str:
    raw_mode = (
        os.getenv("CRAWLER_STARTUP_MODE")
        or getattr(config, "crawler_startup_mode", None)
        or STARTUP_MODE_STRICT
    )
    mode = str(raw_mode).strip().lower()
    if mode not in ALLOWED_STARTUP_MODES:
        logger.warning(
            "Invalid CRAWLER_STARTUP_MODE='{}'; falling back to strict startup.",
            raw_mode,
        )
        return STARTUP_MODE_STRICT
    return mode


def update_startup_observability(state: StartupState) -> None:
    for mode in ALLOWED_STARTUP_MODES:
        STARTUP_MODE.labels(mode=mode).set(1 if mode == state.startup_mode else 0)
    SCHEMA_READY.set(1 if state.schema_ready else 0)
    DEGRADED_DURATION_SECONDS.set(state.degraded_duration_seconds())


def _get_worker_latency_p95_seconds() -> float:
    try:
        metrics = [sample._value.get() for sample in LATENCY_P95._metrics.values()]
    except Exception:
        return 0.0
    if not metrics:
        return 0.0
    return max(metrics)


async def supervise_workers(queue: RadarQueueManager, controller: WorkerPoolController, cfg: WorkerSupervisorConfig):
    while True:
        try:
            lag = await queue.count_scheduled()
            latency_p95 = _get_worker_latency_p95_seconds()
            current = controller.count
            target = current
            decision = "hold"
            reason = "thresholds_not_met"

            if controller.in_cooldown(cfg.scale_cooldown_seconds):
                reason = "cooldown_active"
            else:
                if lag >= cfg.lag_scale_up_threshold and latency_p95 <= cfg.latency_scale_up_threshold:
                    target = min(cfg.max_workers, current + 1)
                    decision = "scale_up" if target > current else "hold"
                    reason = "lag_high_latency_healthy"
                elif lag <= cfg.lag_scale_down_threshold or latency_p95 >= cfg.latency_scale_down_threshold:
                    target = max(cfg.min_workers, current - 1)
                    decision = "scale_down" if target < current else "hold"
                    reason = "lag_low_or_latency_high"

            logger.bind(event="worker_scale_decision").info(
                "Worker scaling decision",
                lag=lag,
                latency_p95=round(latency_p95, 3),
                current_workers=current,
                target_workers=target,
                decision=decision,
                reason=reason,
                min_workers=cfg.min_workers,
                max_workers=cfg.max_workers,
                cooldown_seconds=cfg.scale_cooldown_seconds,
            )

            if target != current:
                await controller.scale_to(target, reason=reason)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Worker supervisor loop error")

        await asyncio.sleep(cfg.check_interval_seconds)

async def bootstrap_after_schema_ready(
    *,
    queue: RadarQueueManager,
    source_bootstrapper: SourceFrontierBootstrapper,
    worker_controller: WorkerPoolController,
    state: StartupState,
) -> None:
    await queue.refresh_crawled_count()
    await source_bootstrapper.enqueue_active_source_seeds()
    await worker_controller.start()
    state.workers_started = True
    if state.degraded_started_at is not None and state.degraded_ended_at is None:
        state.degraded_ended_at = time.monotonic()
    logger.bind(
        event="crawler_startup_state",
        startup_mode=state.startup_mode,
        schema_ready=True,
        degraded_duration_seconds=round(state.degraded_duration_seconds(), 3),
        workers_started=True,
    ).info("Radar schema ready; crawler workers started.")
    update_startup_observability(state)


async def retry_schema_readiness(
    *,
    queue: RadarQueueManager,
    source_bootstrapper: SourceFrontierBootstrapper,
    worker_controller: WorkerPoolController,
    state: StartupState,
) -> None:
    retry_delay = max(1.0, float(os.getenv("SCHEMA_READINESS_RETRY_SECONDS", "30")))

    while not state.workers_started:
        try:
            await asyncio.sleep(retry_delay)
            logger.bind(
                event="schema_readiness_retry",
                startup_mode=state.startup_mode,
                schema_ready=state.schema_ready,
                degraded_duration_seconds=round(state.degraded_duration_seconds(), 3),
            ).info("Retrying Radar schema readiness preflight.")
            await queue.preflight_schema()
            state.schema_ready = True
            update_startup_observability(state)
            await bootstrap_after_schema_ready(
                queue=queue,
                source_bootstrapper=source_bootstrapper,
                worker_controller=worker_controller,
                state=state,
            )
            return
        except asyncio.CancelledError:
            raise
        except Exception:
            state.schema_ready = False
            update_startup_observability(state)
            logger.bind(
                startup_mode=state.startup_mode,
                schema_ready=state.schema_ready,
                degraded_duration_seconds=round(state.degraded_duration_seconds(), 3),
            ).exception("Radar schema still not ready; remaining in degraded startup mode.")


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

    startup_mode = resolve_startup_mode(config)
    state = StartupState(startup_mode=startup_mode)
    update_startup_observability(state)

    max_connect_attempts = int(os.getenv("QUEUE_CONNECT_RETRIES", 3))
    base_backoff_seconds = float(os.getenv("QUEUE_CONNECT_BACKOFF_BASE_SECONDS", 1.0))

    for attempt in range(1, max_connect_attempts + 1):
        try:
            await queue.connect(run_schema_preflight=False)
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

    # ---- Metrics Server ----
    metrics_runner, metrics_site = await start_metrics_server(port=8000)

    source_bootstrapper = SourceFrontierBootstrapper(queue)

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
    supervisor_cfg = load_worker_supervisor_config(default_workers=worker_count)
    worker_count = max(supervisor_cfg.min_workers, min(supervisor_cfg.max_workers, worker_count))

    validate_worker_pool_ratio(worker_count=worker_count, pool_max_size=queue.pool_max_size)

    worker_controller = WorkerPoolController(queue, mongo, initial_workers=worker_count)
    monitor_task: asyncio.Task | None = None
    supervisor_task: asyncio.Task | None = None
    readiness_task: asyncio.Task | None = None

    try:
        # Startup gate: workers should only launch when frontier schema is fully ready.
        await queue.preflight_schema()
        state.schema_ready = True
        update_startup_observability(state)
        await bootstrap_after_schema_ready(
            queue=queue,
            source_bootstrapper=source_bootstrapper,
            worker_controller=worker_controller,
            state=state,
        )
    except Exception:
        state.schema_ready = False
        if startup_mode == STARTUP_MODE_STRICT:
            update_startup_observability(state)
            logger.exception("Radar schema preflight failed in strict startup mode; shutting down.")
            await worker_controller.stop_all()
            if metrics_runner is not None:
                await metrics_runner.shutdown()
                await metrics_runner.cleanup()
            await queue.close()
            await mongo.close()
            await Tortoise.close_connections()
            shutdown_process_pool()
            raise

        state.degraded_started_at = time.monotonic()
        update_startup_observability(state)
        logger.bind(
            startup_mode=state.startup_mode,
            schema_ready=state.schema_ready,
            degraded_duration_seconds=round(state.degraded_duration_seconds(), 3),
            workers_started=state.workers_started,
        ).exception("Radar schema preflight exhausted; starting in degraded mode without crawler workers.")
        readiness_task = asyncio.create_task(
            retry_schema_readiness(
                queue=queue,
                source_bootstrapper=source_bootstrapper,
                worker_controller=worker_controller,
                state=state,
            )
        )

    if state.workers_started:
        monitor_task = asyncio.create_task(monitor_queue_size(queue))
        supervisor_task = asyncio.create_task(supervise_workers(queue, worker_controller, supervisor_cfg))

    shutdown_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    configure_signal_handlers(loop=loop, shutdown_event=shutdown_event)

    logger.bind(
        event="crawler_startup_state",
        startup_mode=state.startup_mode,
        schema_ready=state.schema_ready,
        degraded_duration_seconds=round(state.degraded_duration_seconds(), 3),
        workers_started=state.workers_started,
    ).info("Crawler system started.")

    try:
        while not shutdown_event.is_set():
            update_startup_observability(state)

            if state.workers_started and monitor_task is None:
                monitor_task = asyncio.create_task(monitor_queue_size(queue))
                supervisor_task = asyncio.create_task(supervise_workers(queue, worker_controller, supervisor_cfg))

            try:
                await asyncio.wait_for(shutdown_event.wait(), timeout=5)
            except asyncio.TimeoutError:
                continue
    except asyncio.CancelledError:
        pass
    finally:
        tasks_to_cancel = [
            task
            for task in (monitor_task, supervisor_task, readiness_task)
            if task is not None
        ]
        for task in tasks_to_cancel:
            task.cancel()
        if tasks_to_cancel:
            await asyncio.gather(*tasks_to_cancel, return_exceptions=True)

        await worker_controller.stop_all()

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

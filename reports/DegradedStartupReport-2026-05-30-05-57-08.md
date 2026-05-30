# Degraded Startup Report - 2026-05-30 05:57:08 UTC

## Scope
- Reviewed crawler startup flow in `services/JooyaCrawler/crawler/main.py`.
- Reviewed Radar queue schema preflight and connection handling in `services/JooyaCrawler/crawler/storage/radar_queue_manager.py`.
- Added Prometheus observability metrics in `services/JooyaCrawler/crawler/monitoring/metrics_server.py`.

## Findings
- The previous startup path required a successful Radar frontier schema preflight before the process could expose metrics or remain alive.
- `RadarQueueManager.connect()` always executed schema preflight, which made it impossible for the application layer to choose between strict and degraded startup policies.
- Worker bootstrap, source seed enqueueing, queue metrics, and supervisor loops were all started as a single happy-path sequence, so schema readiness failure had no safe degraded path.

## Changes Implemented
1. Added a startup-mode policy controlled by `CRAWLER_STARTUP_MODE=strict|degraded` with strict as the default.
2. Moved schema readiness into an explicit startup gate in `main.py` by connecting the queue pool without immediate schema preflight and then applying the selected policy.
3. In degraded mode, schema preflight exhaustion no longer crashes the process. The process exposes metrics and remains alive without starting source bootstrap, queue polling, the worker pool, or the worker supervisor until schema readiness is confirmed.
4. Added a delayed background retry loop controlled by `SCHEMA_READINESS_RETRY_SECONDS` (default: 30 seconds). When preflight succeeds, it refreshes the crawled-count limit state, enqueues active source seeds, and starts the worker pool.
5. Added structured startup-state logs including `startup_mode`, `schema_ready`, `degraded_duration_seconds`, and `workers_started`.
6. Added Prometheus gauges for startup observability:
   - `jooya_crawler_startup_mode{mode="strict|degraded"}`
   - `jooya_crawler_schema_ready`
   - `jooya_crawler_degraded_duration_seconds`
7. Updated queue shutdown state tracking so `schema_ready` resets on close/failure and worker shutdown handles a not-yet-started pool cleanly.

## Validation
- `PYTHONDONTWRITEBYTECODE=1 python -m py_compile services/JooyaCrawler/crawler/main.py services/JooyaCrawler/crawler/storage/radar_queue_manager.py services/JooyaCrawler/crawler/monitoring/metrics_server.py` passed.
- `cd services/JooyaCrawler && PYTHONDONTWRITEBYTECODE=1 pytest tests/test_startup_config.py tests/test_radar_queue_manager.py` passed: 39 passed, with existing warnings.
- `cd services/JooyaCrawler && pytest` was run for broad regression coverage. It reported 136 passed and 7 failed. The failures are in pre-existing unrelated suites covering decision version expectations, HTML line-break preservation, robots result truthiness, and XML worker test doubles.

## Operational Notes
- Default behavior remains strict and will fail fast when schema preflight cannot pass.
- To keep the crawler process alive while waiting for migrations/schema readiness, set `CRAWLER_STARTUP_MODE=degraded`.
- In degraded mode, crawler workers are intentionally postponed; this prevents unsafe reads/writes against missing frontier tables/enums.

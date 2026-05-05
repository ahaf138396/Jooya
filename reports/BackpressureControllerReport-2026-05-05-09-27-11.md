# Backpressure Controller Report

## Scope
- Added queue-lag based backpressure control to crawler worker loop.
- Added config-driven thresholds and sleep values.
- Added Prometheus gauge for backpressure visibility.
- Added fail-safe path for very high lag.

## Implemented Changes
1. **Worker throttling based on `count_scheduled`**
   - Added `_apply_backpressure()` in `crawler/worker.py`.
   - Before each dequeue cycle, worker computes queue lag via `count_scheduled()` and sleeps adaptively.
   - Levels:
     - 0: normal
     - 1: soft
     - 2: hard
     - 3: fail-safe

2. **Config-driven thresholds**
   - Added YAML defaults and env overrides:
     - `lag_soft_limit` / `LAG_SOFT_LIMIT`
     - `lag_hard_limit` / `LAG_HARD_LIMIT`
     - `lag_failsafe_limit` / `LAG_FAILSAFE_LIMIT`
     - `backpressure_soft_sleep_seconds` / `BACKPRESSURE_SOFT_SLEEP_SECONDS`
     - `backpressure_hard_sleep_seconds` / `BACKPRESSURE_HARD_SLEEP_SECONDS`
     - `backpressure_failsafe_sleep_seconds` / `BACKPRESSURE_FAILSAFE_SLEEP_SECONDS`
   - Added normalization guards (monotonic limits and sleep floors).

3. **New metric**
   - Added `jooya_backpressure_level` as a Gauge in `crawler/monitoring/metrics_server.py`.
   - Worker sets this gauge every cycle according to current lag band.

4. **Fail-safe mode**
   - For lag >= fail-safe limit, worker enters strongest throttle path with fail-safe sleep.
   - This reduces pressure on enqueue/dequeue/poll cycle during extreme backlog.

## Verification
- Ran:
  - `pytest -q tests/test_config_loader.py tests/test_worker.py`
- Result:
  - 6 passed, 1 warning (pytest config warning, non-blocking).

## Notes
- Design keeps existing queue APIs unchanged and focuses on adaptive worker loop pacing.
- Backpressure failures are isolated with exception handling so crawl loop continues safely.

# Latency Adaptive Worker Manager Report

## Scope
- Implemented rolling latency window inside worker runtime loop.
- Added p95/p99 calculation and adaptive throttling behavior.
- Added gradual recovery (step-up) when latency returns to healthy band.
- Added decision metrics to Prometheus exporter.

## Detailed Changes
1. `services/JooyaCrawler/crawler/worker.py`
   - Added sliding latency window with fixed length 100 samples (`deque(maxlen=100)`).
   - Added percentile helper for linear-interpolated percentile calculation.
   - Added adaptive control thresholds:
     - p95 degrade threshold: `2.0s`
     - healthy recovery threshold: `1.2s`
     - minimum scale: `0.4`
     - step-down: `0.2`
     - step-up: `0.1`
   - Added adaptive throttling path in `_apply_backpressure` using `target_concurrency`-driven sleep.
   - Added startup initialization and continuous updates for decision metrics.
   - Added informative logs on each target concurrency adjustment including p95/p99.

2. `services/JooyaCrawler/crawler/monitoring/metrics_server.py`
   - Added `jooya_target_concurrency{worker}` gauge.
   - Added `jooya_latency_p95_seconds{worker}` gauge.

## Behavioral Outcome
- High p95 latency now triggers automatic throttling by reducing effective worker fetch rate.
- Stable healthy latency gradually restores throughput (controlled step-up), avoiding sudden traffic spikes.
- Decision variables are exported for monitoring and alerting.

## Verification
- Python compile check passed for modified modules.

# Crawler Rate Limit Hardening Report

## Summary
Implemented production-oriented crawler politeness controls:

- Centralized Redis domain state under `rate:domain:{domain}`.
- Atomic Redis Lua script for per-domain request pacing and semaphore acquisition.
- Redis semaphore for in-flight per-domain concurrency limits.
- `robots.txt` `Crawl-Delay` extraction and Redis policy caching.
- Task requeueing when a domain is rate-limited instead of dropping or blocking the worker.
- Adaptive exponential backoff on HTTP `429` and `503` responses.
- Environment-driven queue production pause via `QUEUE_PRODUCTION_COMPLETION_RATIO`, defaulting to `0.5` so link production pauses until at least half of the frontier is done once the backlog threshold is reached.
- Safe default per-domain rate of one request per second and max three concurrent in-flight requests unless overridden by env/config.

## Changed Files

- `services/JooyaCrawler/crawler/utils/domain_rate_limiter.py`
- `services/JooyaCrawler/crawler/utils/robots.py`
- `services/JooyaCrawler/crawler/worker.py`
- `services/JooyaCrawler/crawler/storage/radar_queue_manager.py`
- `services/JooyaCrawler/crawler/utils/config_loader.py`
- `services/JooyaCrawler/requirements.txt`

## Validation

Ran targeted and full crawler tests:

```bash
cd services/JooyaCrawler && pytest tests/test_robots.py tests/test_config_loader.py tests/test_radar_queue_manager.py
```

Result: 44 passed, 1 existing pytest config warning.

```bash
cd services/JooyaCrawler && pytest
```

Result: 157 passed, 19 existing deprecation/config warnings.

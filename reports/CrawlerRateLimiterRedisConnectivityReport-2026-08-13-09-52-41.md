# Crawler Rate Limiter / Redis Queue / Redis Schemas Connectivity Report

## Scope
- Verified crawler wiring for the Redis-backed `DomainRateLimiter` used by workers.
- Verified Redis Streams queue adapter and crawler Redis message schema modules remain importable and covered by tests.
- Fixed runtime defects found during inspection.

## Findings
1. `Worker.process_url` already calls `DomainRateLimiter.acquire()` before network fetches and requeues delayed tasks through `RadarQueueManager.reschedule()` when Redis returns a domain-rate-limit decision.
2. `Worker.process_url` calls `DomainRateLimiter.register_response(url, status_code, latency_seconds)` after every fetch and expects a `DomainHealthDecision` for metrics.
3. `DomainRateLimiter.register_response()` accepted only `(url, status_code)` and returned `None`, which could crash worker fetch handling when accessing `health_decision.paused`.
4. `DomainRateLimiter.acquire()` and `release()` called `_expire_domain_keys()`, but the helper was missing, which could crash rate-limit acquire/release paths.
5. Redis queue and Redis schemas are present in crawler packages through `crawler.queues.RedisStreamsQueueAdapter` and `crawler.schemas.CrawlTaskMessage`; existing tests validate serialization, deserialization, enqueue, dequeue, ACK, pending-claim, DLQ, NOGROUP lazy creation, and poison payload handling.

## Changes Made
- Added a robust `DomainRateLimiter.register_response()` contract that always returns `DomainHealthDecision` and accepts latency seconds.
- Added adaptive latency throttling by writing `latency_delay_ms` into the Redis domain policy hash for slow successful responses.
- Added adaptive backoff decisions for HTTP 429/503 responses.
- Added Redis key TTL maintenance via `_expire_domain_keys()` for rate limiter policy/semaphore/backoff/pause keys.
- Ensured robots crawl-delay updates also refresh Redis key TTLs.
- Added focused tests for the rate limiter worker-facing response contract, backoff behavior, latency throttle behavior, and Redis TTL maintenance.

## Validation
- `python -m pytest services/JooyaCrawler/tests/test_domain_rate_limiter.py services/JooyaCrawler/tests/test_redis_streams_queue_adapter.py services/JooyaCrawler/tests/test_worker_domain_policy.py`
- Result: 26 passed. Warnings were limited to existing pytest/tortoise deprecation/config warnings.

## Conclusion
The crawler rate limiter is now correctly connected to the worker call path and no longer has signature/return-value/helper gaps that would break runtime operation. Redis queue and Redis schemas remain connected through crawler package exports and their existing adapter/schema behavior is verified by tests.

## Full Regression Pass
- `python -m pytest services/JooyaCrawler/tests`
- Result: 178 passed. Existing warnings are pytest config, Tortoise deprecations, uvloop deprecations, and one existing `asyncio.iscoroutinefunction` deprecation.

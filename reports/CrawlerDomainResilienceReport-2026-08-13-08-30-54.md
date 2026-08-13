# Crawler Domain Resilience Report

## Scope
Reviewed and upgraded crawler domain pacing, Redis state lifecycle, queue requeue behavior, Prometheus observability, and registrable-domain normalization.

## Implemented Controls

### 1. Circuit Breaker
- Added Redis-backed per-domain request/error counters under `rate:domain:{domain}:requests_total` and `rate:domain:{domain}:requests_error`.
- Domains are switched to `PAUSED` state when the configured error ratio threshold is reached after the minimum request count.
- Default controls:
  - `DOMAIN_CIRCUIT_ERROR_RATIO=0.8`
  - `DOMAIN_CIRCUIT_MIN_REQUESTS=10`
  - `DOMAIN_CIRCUIT_WINDOW_SECONDS=600`
  - `DOMAIN_CIRCUIT_PAUSE_SECONDS=3600`
- The Lua acquisition path blocks paused domains before tokens are granted.

### 2. Dynamic Latency Throttling
- Response latency is passed into the domain limiter.
- High latency writes `latency_delay_ms` into the domain policy hash.
- The shared Redis acquire script uses the maximum of default delay, robots delay, and latency delay.
- Recovery latency removes `latency_delay_ms` so domains can return to normal pacing.

### 3. Prometheus Metrics
- Added `crawler_rate_limit_hits_total` with labels `worker` and `reason`.
- Added `crawler_domain_delay_seconds` histogram with labels `worker` and `reason`.
- Worker records metric events for domain policy delay, centralized rate limits, pauses, and circuit-open events.

### 4. Redis TTL
- Added a 24-hour default TTL for `rate:domain:{domain}:*` keys via `DOMAIN_RATE_LIMIT_KEY_TTL_SECONDS=86400`.
- TTL is refreshed after acquisition, release, robots delay writes, request/error accounting, latency policy writes, and backoff updates.

### 5. Delayed Requeue
- Existing queue-level `scheduled_for` delayed requeue path is preserved and now explicitly used for Redis domain limit waits and domain policy waits.
- This avoids immediate requeue busy-spinning when long backoff or paused-domain delays exist.

### 6. FQDN / Registrable Domain Handling
- Added `tldextract` dependency.
- `get_domain()` now returns the registrable domain for crawl-budget grouping, so subdomains share the parent domain budget.
- Added fallback handling for common multi-part public suffixes when `tldextract` is unavailable.
- Added test coverage for `.co.ir` and `.com.au` domains.

### 7. Backoff Reset
- Added success tracking for HTTP 200 responses.
- After `DOMAIN_BACKOFF_SUCCESS_RESET_THRESHOLD=3` successful responses, exponential backoff keys are deleted so domains do not remain permanently slow.

## Validation
- Ran focused unit tests for URL normalization and domain-policy worker behavior.
- Ran Python bytecode compilation checks for modified crawler modules.

## Notes
- The circuit breaker considers status `0`, HTTP `429`, and HTTP `5xx` responses as error events for domain health accounting.
- Redis state hash records `status=PAUSED`, `error_ratio`, and `paused_until_ms` for inspection/operations.

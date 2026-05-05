# ForceRecrawlErrorHandling Report

## Scope
- Added domain-level distinguishable exception for missing source in `force_recrawl`.
- Mapped missing-source error to API HTTP 404 with stable `SOURCE_NOT_FOUND` code.
- Preserved `OperationResponse` success contract and added explicit no-op logging for zero candidates.
- Added API tests for existing/missing source and valid source with zero recrawl candidates.

## Files Changed
1. `radar/domain/services/scheduler_service.py`
2. `radar/api/routes/scheduler.py`
3. `test/test_scheduler_service.py`
4. `test/test_scheduler_force_recrawl_api.py` (new)

## Validation Checklist
- [x] Missing source now raises `SourceNotFoundError` (domain-specific and distinguishable).
- [x] Scheduler route translates this to HTTP 404 with `error_code=SOURCE_NOT_FOUND`.
- [x] Success response remains `OperationResponse` even when count is 0 for valid source.
- [x] Added no-op operational log for count=0.
- [x] Added API tests for found/not-found/zero-candidate scenarios.

## Notes
- No schema change was required to preserve the current API success response model.
- The new log message is emitted at `INFO` level and is searchable by fixed text: `Force recrawl no-op: no eligible recrawl candidates`.

# Scheduler Routes UoW Migration Report

## Job Metadata
- Job: Scheduler Routes UoW migration for `refresh_seeds` and `reschedule_seeds`
- Date: 2026-04-27
- Time (UTC): 12:10
- Repository: `/workspace/Jooya`

## Requested Changes
1. Wrap seed scheduling route calls in `with scheduler.unit_of_work.transactional():` when UoW exists.
2. Preserve no-UoW fallback behavior.
3. Add/extend API tests to verify UoW usage in refresh/reschedule routes.
4. Add extra rollback/commit test only if needed.

## Implementation Details
### 1) `refresh_seeds` route updated
- File: `services/jooya_radar/radar/api/routes/discovery.py`
- Change:
  - Added UoW-aware branch:
    - If `scheduler.unit_of_work` exists, `schedule_seeds_for_source(...)` is executed inside `with scheduler.unit_of_work.transactional():`.
  - Added explicit fallback branch to preserve old compatibility path when UoW is absent.

### 2) `reschedule_seeds` route updated
- File: `services/jooya_radar/radar/api/routes/sources.py`
- Change:
  - Added UoW-aware branch around `schedule_seeds_for_source(...)` with the same route semantics and payload.
  - Preserved non-UoW fallback path.

### 3) API dependency test expansion
- File: `services/jooya_radar/test/test_scheduler_api_dependencies.py`
- Enhancements:
  - Added `_FakeSession` so existing dependency test remains valid after route transaction wrapping (prevents `in_transaction` attribute errors).
  - Added `_TrackingUnitOfWork` and `_SchedulerWithUoW` test doubles.
  - Added test `test_refresh_and_reschedule_seeds_run_inside_unit_of_work` that verifies:
    - both endpoints return 200 and expected payload,
    - transactional context enters/exits once per route,
    - scheduler method is invoked while transaction context is active.

## Validation / Checks
- Ran focused test suite:
  - `pytest -q services/jooya_radar/test/test_scheduler_api_dependencies.py`
- Result: **2 passed**.

## Commit Risk Assessment
- Behavioral risk: **Low** (only wraps existing scheduling calls in transaction boundary when available).
- Compatibility risk: **Low** (fallback path kept intact).
- Test coverage: **Improved** with explicit UoW-invocation verification for both endpoints.

## Notes on Rollback/Commit Unit Tests
- Additional rollback/commit unit test was deemed optional for this change set because:
  - transactional behavior is already encapsulated by `UnitOfWork.transactional()` and existing DB/session semantics,
  - API route-level verification now ensures both route entry points exercise UoW boundaries.
- If desired later, a dedicated unit test can assert DB-level commit/rollback effects by injecting a failing scheduler/repository call under a real or instrumented SQLAlchemy session.

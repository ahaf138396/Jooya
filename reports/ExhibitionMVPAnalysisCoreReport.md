# Exhibition MVP Analysis Core Report

- Workstream: EX-02 — Analysis Run and crawl isolation
- Date: 2026-12-01
- Repository: `ahaf138396/Jooya`
- Base: `master` at `002d8355ada511c51dbd5f017df2d745dfd2ee0d`
- Branch: `codex/ex-02-analysis-run`
- Related issue: [#101](https://github.com/ahaf138396/Jooya/issues/101)
- Status: Backend foundation implemented; release verification incomplete

## Scope and baseline

EX-01 found no independent Analysis Run model or API. Radar Sources and the shared Crawler frontier are designed for long-lived operational crawling, so this change adds isolated run and page tables inside Radar rather than assigning runs to Sources or the global frontier.

The operator API is authenticated through Radar's existing default API authentication. A run is LIVE, starts QUEUED, records its own URL scope, counters, timestamps, page evidence, and snapshot, and admits at most 10 unique page attempts.

## Changed files

- `services/jooya_radar/radar/domain/models.py` — AnalysisRun and AnalysisPage persistence models.
- `services/jooya_radar/alembic/versions/20261201_090000_add_analysis_runs.py` — additive migration and rollback.
- `services/jooya_radar/radar/domain/services/analysis_service.py` — URL validation, run-scoped crawl, page extraction, atomic admission, and partial-result handling.
- `services/jooya_radar/radar/api/routes/analysis_runs.py` — authenticated create/list/read API.
- `services/jooya_radar/radar/main.py` — route registration.
- `contracts/api/v1/openapi.json` — API paths and response schemas.
- `services/jooya_radar/test/test_analysis_service.py` — URL, redirect, concurrency, deduplication, and partial-failure tests.
- `services/jooya_radar/test/test_api_schema_contract.py` — Analysis Run response contract check.
- `services/jooya_radar/test/test_migration_compatibility.py` — updated migration head and additive migration rollback checks.

## Decisions and limitations

- The existing Crawler queue cannot provide run isolation because its budget and frontier are shared with Sources. This implementation uses a small Radar-side coordinator and the existing `httpx` dependency instead of coupling exhibition runs to that global queue.
- HTTP and HTTPS are accepted. Private or non-global DNS answers are rejected before requests, redirects are checked and limited to the run's host/port scope, HTML is capped at 2 MiB per response, and request timeouts are set. The HTTP client resolves DNS again when it opens a socket, so a DNS-rebinding race remains possible without a pinned network transport or egress policy.
- The 10-page reservation uses an atomic database update with a per-run unique URL constraint. The concurrency test uses SQLite; PostgreSQL concurrency behavior and live database migrations still require deployment verification.
- The crawl is sequential and runs as a FastAPI background task. Process restarts do not resume QUEUED or RUNNING jobs. Durable worker recovery, robots-policy integration, scoring, dashboard, PDF, and Demo Mode remain outstanding work.
- `scoring_version` is `unscored-v1`; this phase produces extraction evidence only and does not claim SEO scores.
- No Docker daemon is available in this environment, and no deployment endpoint or database was supplied. The migration has not been applied to a live database.

## Verification

From `services/jooya_radar`:

| Command | Result |
|---|---|
| `python -m pytest -q test/test_analysis_service.py test/test_api_schema_contract.py test/test_migration_compatibility.py::test_migration_revisions_form_single_forward_apply_chain_with_downgrades test/test_migration_compatibility.py::test_migration_rollbacks_cover_tables_columns_and_indexes_created_by_upgrades test/test_migration_compatibility.py::test_analysis_run_migration_adds_and_rolls_back_isolated_run_tables` | 16 passed |
| `python -m pytest -q` | 85 passed, 3 failed |
| `alembic heads` | `20261201_090000 (head)` |
| `python -m compileall -q ...` | Passed |

The full suite failures are:

1. `test_latest_migration_set_preserves_radar_required_runtime_tables_and_columns` — missing ignored/untracked `core/configs/structure_only.sql` fixture.
2. `test_latest_migration_set_preserves_crawler_and_radar_runtime_enums` — same missing fixture.
3. `test_is_allowed_uses_cached_rules_and_refreshes_when_expired` — existing robots-policy test expects `True`, but the current service returns `False` for its cached `Disallow: /private` rule. This change does not modify robots behavior.

The robots failure was reproduced on the original local `master` checkout with `python -m pytest -q services/jooya_radar/test/test_robots_service.py::test_is_allowed_uses_cached_rules_and_refreshes_when_expired` (1 failed), confirming it predates this branch.

The test warnings include existing pytest-asyncio deprecations. `git diff --check` completed without whitespace errors.

## Unverified items and risks

- Docker engine check failed because `dockerDesktopLinuxEngine` was unavailable. Container startup, environment interpolation, database connectivity, migration application, and actual network fetches were not verified.
- The existing migration chain's clean-database bootstrap issue remains as documented in EX-01.
- There are no GitHub Actions workflow files on `master`; CI status for this change is unavailable.
- The failed full-suite checks must be resolved or explicitly accepted before merge under the repository's exhibition workflow.
- Dashboard integration, score/finding rules, Persian PDF, offline Demo Mode, robots handling, and end-to-end operator flow remain for later phases.

## Commit

Implementation: `30a4687ae04263a2a5eaa6f178350b2df3e5e1fb`.

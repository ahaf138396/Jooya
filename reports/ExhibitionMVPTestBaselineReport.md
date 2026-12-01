# Exhibition MVP Test Baseline Report

- Workstream: EX-06 — Clean-checkout test blockers
- Date: 2026-12-01
- Repository: `ahaf138396/Jooya`
- Base: EX-05 branch `codex/ex-05-offline-demo` at `91cf4ae0cc505fab8eade0ce32c951ad68a2f8db`
- Branch: `codex/ex-06-radar-test-baseline`
- Related issue: [#109](https://github.com/ahaf138396/Jooya/issues/109)
- Status: Fix implemented; draft review pending

## Scope and baseline

The full Radar suite previously had three failures: two tests read a missing, ignored `core/configs/structure_only.sql` file; the robots-cache test expected `/private` to be allowed despite the cached `JooyaBot/1.0` rule explicitly disallowing it. The crawler schema-sync suite also depended on that missing file and two tests assumed constraints would be emitted as `ALTER TABLE` statements.

## Changes

- Added a tracked deterministic shared-schema test fixture at `core/configs/structure_only.sql` and an ignore exception. The fixture contains the shared Radar/Crawler enums and the runtime `sources`, `source_stats`, and `urls_frontier` contracts. It is not a production database dump.
- Updated schema-sync assertions to accept the equivalent inline table constraints represented in the fixture.
- Corrected the cached robots test to expect `/private` to be disallowed and retain the allowed result after the expired cache refreshes.

No application runtime, migration, or deployed database schema was changed.

## Verification

| Command | Result |
|---|---|
| `python -m pytest -q` from `services/jooya_radar` | 98 passed |
| `python -m pytest -q tests/test_schema_sync.py` from `services/JooyaCrawler` | 4 passed |
| `git diff --check` | Passed |

## Deployment evidence and remaining work

- `docker info --format '{{.ServerVersion}}'` returned `29.9.2`, so a local Docker daemon is reachable.
- A clean EX-06 worktree has no `core/.env` or Mongo/Redis bind-mounted config files. The original user checkout does contain those local files; their values were not read or printed.
- `docker compose -f core/docker-compose.yml --env-file core/.env config --quiet` passed in the original checkout. This validates Compose interpolation only; it does not prove that the services start or become healthy.
- `docker ps -a` showed no containers running. The original checkout has existing `core_*` data volumes, so no service was started and no deployment or browser end-to-end verification is claimed.
- The clean-install admin password-change path and deployment configuration still need an exhibition-ready rehearsal. GitHub has no CI status checks for this branch.

## Risks

The shared schema file exists to make the repository's contract tests reproducible; it is deliberately not a replacement for a migration run against PostgreSQL. Deployment must still be verified with the actual secrets/configuration and a clean database.

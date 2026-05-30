# Radar Testing Layers Report

## Scope

Implemented three additional test layers for Radar/Crawler contract safety:

1. API schema contract tests validating runtime response payloads against `contracts/api/v1/openapi.json`.
2. DB ↔ API consistency tests for source, frontier, and stats entities, covering names, types, nullability, and enums.
3. Migration compatibility/schema-sync tests covering revision-chain shape, rollback operations, required tables/columns, runtime enums, and crawler-facing schema contracts.

## Detailed Changes

### API schema contract tests

- Added contract-driven response validation for sources, stats, scheduler operation responses, and debug frontier sample responses.
- The tests load the repository OpenAPI contract and validate route-returned payloads after Pydantic response serialization.
- The lightweight validator checks required fields, primitive JSON types, arrays/objects, enum membership, constants, numeric bounds, string minimum length, and nullable `anyOf` forms used by the generated OpenAPI schema.

### DB ↔ API consistency tests

- Added tests that compare Pydantic response fields with SQLAlchemy ORM columns for:
  - `SourceRead` ↔ `sources`
  - `FrontierEntry` ↔ `urls_frontier`
  - `StatsRead` ↔ `source_stats`
- Checks include field naming, compatible JSON/Python types, nullable DB columns represented as nullable API fields, and OpenAPI enum value parity for `FrontierStatus` and `ErrorCategory`.

### Migration compatibility tests

- Added migration-chain validation for a single reachable Alembic revision chain from root to current head.
- Added smoke checks requiring each migration to expose both `upgrade()` and `downgrade()` operations and rollback coverage for created tables, added columns, and created indexes where detectable.
- Added latest-migration compatibility checks ensuring runtime tables/columns used by Radar remain available either in `structure_only.sql` or through Alembic migrations.
- Added checks for latest page metadata analytics migration table/index compatibility.

### Expanded crawler schema-sync pattern

- Expanded `services/JooyaCrawler/tests/test_schema_sync.py` from enum-only assertions into table/column-level schema checks for `urls_frontier`, `sources`, and `source_stats`.
- The crawler sync test now validates column types/default/nullability fragments and important constraints/FKs while still preserving enum synchronization checks.

## Verification

- `cd services/jooya_radar && PYTHONPATH=. pytest test/test_api_schema_contract.py test/test_db_api_consistency.py test/test_migration_compatibility.py` — passed, 11 tests.
- `cd services/JooyaCrawler && PYTHONPATH=. pytest tests/test_schema_sync.py` — passed, 4 tests; pytest emitted an existing config warning for `asyncio_default_fixture_loop_scope`.

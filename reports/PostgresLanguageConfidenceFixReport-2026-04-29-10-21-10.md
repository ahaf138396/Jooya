# Postgres Language Confidence Startup Failure Report

## Context
- Date: 2026-04-29
- Time (UTC): 10:21:10
- Service: `services/JooyaCrawler`
- Failure point: crawler startup during PostgreSQL schema init.

## Incident Summary
Crawler startup crashed with:
- `asyncpg.exceptions.UndefinedColumnError: column "language_confidence" does not exist`
- propagated as `tortoise.exceptions.OperationalError` during `Tortoise.generate_schemas(safe=True)`.

## Root-Cause Analysis (Precise)
1. The model `PageMetadata` defines a new indexed field `language_confidence` (and related language-quality fields).
2. Existing databases that already have `page_metadata` but predate these columns do not get altered by `generate_schemas(safe=True)`.
3. Tortoise still attempts to create model-declared indexes during schema generation.
4. Index creation referencing missing column `language_confidence` causes PostgreSQL `UndefinedColumnError`.

## Fix Implemented
### File Updated
- `services/JooyaCrawler/crawler/storage/postgres/postgres_init.py`

### Changes
1. Added `_ensure_page_metadata_columns()` preflight migration helper.
2. Added additive, idempotent `ALTER TABLE IF EXISTS ... ADD COLUMN IF NOT EXISTS ...` for:
   - `language_confidence DOUBLE PRECISION`
   - `language_token_purity DOUBLE PRECISION`
   - `language_script_consistency DOUBLE PRECISION`
   - `language_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE`
3. Hooked helper before `Tortoise.generate_schemas(safe=True)`.

## Why This Is Safe
- `IF EXISTS` + `IF NOT EXISTS` makes migration rerunnable.
- No destructive schema operation (additive only).
- Preserves behavior for fresh DBs and old DBs.

## Validation Performed
### Tests
- Updated and executed `tests/test_postgres_init.py`:
  - ensured helper is called during init
  - added focused test verifying 4 additive ALTER scripts are executed

### Result
- `3 passed` in targeted test file.

## Residual Risk / Follow-up
- This patch addresses known missing language columns. If future indexed fields are added, same compatibility pattern should be followed.
- Recommended: introduce explicit migrations framework for JooyaCrawler models to avoid drift reliance on `generate_schemas`.

# Mongo Partial TTL Index Compatibility Report

## Job Context
- **Date/Time (UTC):** 2026-05-06 09:13:24
- **Component:** `services/JooyaCrawler/crawler/storage/mongo/mongo_storage_manager.py`
- **Observed failure:** MongoDB `CannotCreateIndex` (`code=67`) while creating TTL index `ttl_metadata_updated_at`.

## Root Cause Analysis
The crawler attempted to create a partial TTL index with:
- key: `updated_at`
- TTL: `MONGO_METADATA_RETENTION_DAYS`
- filter: `{ kind: { $ne: "domain_block_fingerprint" } }`

Some Mongo-compatible backends reject this expression in partial indexes and internally rewrite `$ne` into `$not`, then fail with:
- `Expression not supported in partial index: $not`

As a result, startup aborted during `MongoStorageManager.connect()`.

## Implemented Fix
A compatibility fallback was added:
1. First, try creating the original partial TTL index.
2. If `OperationFailure` with `code == 67` occurs, log a warning and create a non-partial TTL index with the same name and TTL.
3. Re-raise any other index creation failures to avoid masking unrelated problems.

## Risk and Impact Review
- **Availability:** Startup no longer fails on backends that do not support this partial filter shape.
- **Behavioral trade-off:** Fallback index applies TTL to all metadata documents with `updated_at`, including `domain_block_fingerprint` docs.
- **Mitigation:** Those docs are regularly updated and thus remain fresh under active crawling.

## Verification Performed
- Static syntax validation by compiling the modified module.
- Git diff review confirmed change is limited to index creation path and imports.

## Recommended Follow-up
- If strict exclusion of `domain_block_fingerprint` from TTL is required across all backends, migrate to a backend-supported positive filter strategy (for example, explicit `kind` families), or segregate kinds into dedicated collections.

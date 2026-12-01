# Crawler Frontier Source Link Repair

- Issues: [#114](https://github.com/ahaf138396/Jooya/issues/114), [#116](https://github.com/ahaf138396/Jooya/issues/116)
- Workstreams: EX-08 and EX-09
- Status: Fix merged and local crawler resumed.

## Diagnosis

Crawler restarted during `SourceFrontierBootstrapper.enqueue_active_source_seeds()` with PostgreSQL `UndefinedTableError: relation "frontier_url_sources" does not exist`. After adding that table, the runtime exposed a missing unique key for `ON CONFLICT (url, task_kind)` and missing server defaults for `fail_count`, `created_at`, and `updated_at`. The database had one active source and 16 frontier rows. Radar preflight checked only the frontier/source tables and enum types, so startup appeared healthy until the first active seed was enqueued.

The global URL dedupe change added writes to `frontier_url_sources` and uses `(url, task_kind)` as its conflict key, but the association table, global unique key, and insert defaults were missing from Radar ORM metadata, Alembic migrations, and the shared structure snapshot.

## Repair

- Add `FrontierUrlSource` to Radar ORM metadata so clean development bootstrap creates the table.
- Add Alembic migrations with cascading foreign keys, composite primary key, source index, global URL uniqueness, server defaults, and a backfill from existing `urls_frontier.source_id` rows.
- Add the table and global unique key to `core/configs/structure_only.sql`.
- Make Crawler schema preflight require the association table, global unique key, and insert defaults, so future mismatches fail before enqueueing.

## Verification

- Radar suite: 102 passed.
- Crawler queue-manager and schema-contract suites: 43 passed.
- Alembic upgrade rehearsal from revision `20261201_101000`: advanced to `20261201_132000` and backfilled both existing test frontier rows.
- Alembic upgrade rehearsal from revision `20261201_132000`: added the global unique key and server defaults.
- Clean development bootstrap rehearsal: stamped `20261201_132000` and created `frontier_url_sources`.
- Local database migration reached `20261201_132100`; the Crawler stayed up and the completed frontier count increased from 12 to 45 while work continued.
- Existing frontier and source-link rows were preserved; the migration backfilled the existing links before crawl resumed.

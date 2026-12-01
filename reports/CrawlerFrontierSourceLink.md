# Crawler Frontier Source Link Repair

- Issue: [#114](https://github.com/ahaf138396/Jooya/issues/114)
- Workstream: EX-08
- Status: Fix implemented; local database migration pending PR merge.

## Diagnosis

Crawler restarted during `SourceFrontierBootstrapper.enqueue_active_source_seeds()` with PostgreSQL `UndefinedTableError: relation "frontier_url_sources" does not exist`. The database had one active source and 16 frontier rows, but no association table. Radar preflight checked `urls_frontier`, `sources`, and enum types only, so startup appeared healthy until the first active seed was enqueued.

The global URL dedupe change added writes to `frontier_url_sources`, but the table was missing from Radar ORM metadata, Alembic migrations, and the shared structure snapshot.

## Repair

- Add `FrontierUrlSource` to Radar ORM metadata so clean development bootstrap creates the table.
- Add an Alembic migration with cascading foreign keys, composite primary key, source index, and a backfill from existing `urls_frontier.source_id` rows.
- Add the table to `core/configs/structure_only.sql`.
- Make Crawler schema preflight require the association table, so a missing migration is reported before enqueueing.

## Verification

- Radar suite: 101 passed.
- Crawler queue-manager and schema-contract suites: 39 passed.
- Alembic upgrade rehearsal from revision `20261201_101000`: advanced to `20261201_132000` and backfilled both existing test frontier rows.
- Clean development bootstrap rehearsal: stamped `20261201_132000` and created `frontier_url_sources`.
- Compose and production database changes will be applied after merge; existing rows are backfilled by the migration.

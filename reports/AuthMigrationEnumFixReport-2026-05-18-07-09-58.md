# Auth Migration Enum Fix Report

- Root cause: ENUM `userrole` was created explicitly and then re-created implicitly during `op.create_table`, causing DuplicateObject on Postgres.
- Fix: switched to `postgresql.ENUM(..., create_type=False)` so table creation does not attempt a second CREATE TYPE.
- Kept explicit `create(checkfirst=True)` and matched downgrade drop via PostgreSQL ENUM type.

# Auth Default Admin Seed Report

## Scope
- Service: `services/jooya_radar`
- Objective: make auth user bootstrap deterministic and safe for repeated migrations.

## Changes Implemented
1. Updated auth migration `20260518_130000_add_users_auth_tables.py`:
   - Added `must_change_password` column to `users` table schema with default `true`.
   - Added deterministic seed insert for `username=admin` with `ON CONFLICT (username) DO NOTHING`.
   - Seed password uses service hash standard via `hash_password("1234")`.
   - Insert operation is idempotent and safe on re-run.

2. Updated domain model `User`:
   - Added `must_change_password: bool` mapped column.

3. Updated auth password service:
   - Added `hash_password(password: str) -> str`.
   - `verify_password` now compares against `hash_password` output for single hashing standard.

4. Updated login behavior:
   - If credentials are correct but `must_change_password=True`, login is denied with `403` and audit reason `password_change_required`.

## Downgrade Compatibility
- Existing downgrade flow remains compatible:
  - Drops dependent auth tables first.
  - Drops `users` table (which now contains `must_change_password` and seeded row) safely.
  - Drops enum with `checkfirst=True`.

## Validation
- Python compile validation executed for changed files and passed.

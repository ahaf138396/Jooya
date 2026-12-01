# Exhibition MVP Database and Admin Bootstrap

- Workstream: EX-07 — Radar bootstrap and first login
- Repository: ahaf138396/Jooya
- Branch: codex/ex-07-db-bootstrap
- Related issue: #111
- Status: Implemented and locally verified

## Scope

Make a clean development/exhibition Compose start create the Radar ORM schema and initial admin, preserve Crawler data, and provide a usable forced first-login password change.

## Baseline evidence

- The local database contained Crawler-owned tables but lacked Radar's users table; the login endpoint raised PostgreSQL UndefinedTable.
- The existing Alembic root assumes a pre-existing Radar frontier table and index, so a clean database cannot run the current migration chain directly.
- The auth migration marked its seeded admin as requiring a password change, while the login endpoint rejected that user before issuing a token.
- The password-change endpoint required authentication and the UI had no first-login change form.

## Implementation

- Add an opt-in development bootstrap. It creates only missing Radar ORM tables, adds the initial admin if absent, and records the current schema at Alembic head. It is limited to ENV=dev, development, or local.
- Compose enables this bootstrap by default for local exhibition runs and starts Crawler after Radar is healthy.
- The initial admin password comes from RADAR_INITIAL_ADMIN_PASSWORD; local development falls back to 1234 when it is unset. The first login must change it.
- First-login access tokens carry a password-change claim. Protected API routes reject those tokens except for the profile and password-change flow.
- The Persian/English Radar panel now prompts for a new password before showing protected modules.
- Add Psycopg 3 to the Radar image dependencies to match postgresql+psycopg URLs.

## Clean start procedure

From the repository root, with the local `core/.env` configured:

```powershell
docker compose -f core/docker-compose.yml up -d --build radar radar_panel crawler
docker compose -f core/docker-compose.yml ps radar crawler
docker compose -f core/docker-compose.yml logs --tail=100 radar
```

Set `RADAR_INITIAL_ADMIN_PASSWORD` in `core/.env` to choose the initial admin password. If it is unset, the development-only fallback is `1234`. Sign in as `admin` and complete the forced password change before using protected modules. Radar's bootstrap is idempotent after Alembic has been stamped; repeat the same Compose command to restart/update the exhibition services without dropping the database volume.

## Verification

- Radar unit/API suite: 100 passed.
- Crawler schema contract suite: 4 passed.
- Clean isolated PostgreSQL rehearsal: schema creation and Alembic stamp succeeded; first admin login required a password change; protected sources API returned 403 before the change; password change and new-password login succeeded.
- Compose YAML parsed successfully and `git diff --check` passed.
- Radar UI TypeScript and Vite production build passed earlier in this work session. A second Docker-based frontend build was stopped because its npm package installation stalled without progress.
- Full Crawler suite was attempted in the local Python 3.14 environment and reported 62 failures / 116 passes outside the targeted schema contract checks; this EX-07 change only affects Crawler startup ordering in Compose.
- `docker compose config` could not be run from the isolated worktree because the ignored local `core/.env` is not present there; no secret-bearing env file was copied into the worktree.

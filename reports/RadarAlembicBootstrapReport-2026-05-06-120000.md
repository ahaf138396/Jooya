# Radar Alembic Bootstrap Report

## Scope
- ایجاد ساختار Alembic برای `services/jooya_radar`
- اتصال metadata برای پشتیبانی autogenerate
- مستندسازی upgrade/rollback path
- افزودن اسکریپت dump محدود به schema سرویس Radar

## Changes
1. Added Alembic bootstrap files:
   - `services/jooya_radar/alembic.ini`
   - `services/jooya_radar/alembic/env.py`
   - `services/jooya_radar/alembic/script.py.mako`
   - `services/jooya_radar/alembic/versions/.gitkeep`
2. Added service-scoped schema dump script:
   - `services/jooya_radar/scripts/dump_radar_schema.sh`
3. Added dump output documentation:
   - `services/jooya_radar/schema_dumps/README.md`
4. Extended service README with exact migration and rollback commands.

## Verification checklist
- Alembic config points to `settings.resolved_database_url`.
- `target_metadata = Base.metadata` and model import ensures metadata registration.
- Dump script only includes Radar tables (`sources`, `urls_frontier`, `robots_cache`, `source_stats`, `api_error_events`).
- Dump filenames are timestamped for versioning and `latest` copy maintained.

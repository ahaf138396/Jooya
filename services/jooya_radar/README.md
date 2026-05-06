# Jooya Radar Service

Minimal Radar service for Jooya search engine. Implements FastAPI application with layered architecture and background workers for scheduling, robots refresh, and stats aggregation.

## Running locally

```
uvicorn radar.main:app --reload --host 0.0.0.0 --port 8000
```

## Env موردنیاز

| Variable | Required | توضیح |
| --- | --- | --- |
| `APP_HOST` | خیر | آدرس bind سرویس Radar (پیش‌فرض `0.0.0.0`). |
| `APP_PORT` | خیر | پورت اجرای API (پیش‌فرض `8000`). |
| `DATABASE_URL` | بله* | DSN پایگاه‌داده؛ اگر `RADAR_DATABASE_URL` ست باشد می‌تواند خالی بماند. |
| `RADAR_DATABASE_URL` | بله* | DSN مخصوص Radar؛ در صورت وجود، روی `DATABASE_URL` اولویت دارد. |
| `LOG_LEVEL` | خیر | سطح لاگ سرویس. |

> `*` حداقل یکی از `DATABASE_URL` یا `RADAR_DATABASE_URL` باید مقدار داشته باشد.

## Workers

- `python -m radar.workers.scheduler_worker`
- `python -m radar.workers.robots_worker`
- `python -m radar.workers.stats_worker`

## Static check

```bash
python core/checks/check_radar_env_alignment.py
```


## مستندات قرارداد پاسخ

- [گزارش فعالیت مدل‌های پاسخ](./reports/RESPONSE_MODEL_ACTIVITY_REPORT.md)
- [راهنمای مدل‌های پاسخ](./reports/RESPONSE_MODEL_GUIDE.md)
- [سیاست نگه‌داری خطاهای API (۳۰ روزه)](../../reports/api_error_events_retention_policy.md)


## Alembic migrations

ایجاد migration جدید (autogenerate):

```bash
cd services/jooya_radar
alembic revision --autogenerate -m "<message>"
```

### Upgrade path

```bash
cd services/jooya_radar
alembic upgrade head
```

یا برای یک revision مشخص:

```bash
alembic upgrade <revision_id>
```

### Rollback path

یک مرحله rollback:

```bash
cd services/jooya_radar
alembic downgrade -1
```

rollback تا revision مشخص:

```bash
alembic downgrade <revision_id>
```

rollback کامل:

```bash
alembic downgrade base
```

## Radar schema dump (service-scoped)

```bash
cd services/jooya_radar
RADAR_DATABASE_URL="postgresql+psycopg2://..." ./scripts/dump_radar_schema.sh
```

- خروجی نسخه‌دار در `schema_dumps/radar-schema-YYYYMMDD-HHMMSS.sql`
- آخرین خروجی در `schema_dumps/radar-schema-latest.sql`

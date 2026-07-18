# Production Readiness Hardening Report - 2026-07-18 17:25:18 UTC

## دامنه کار
این گزارش توضیح می‌دهد موارد مطرح‌شده برای سخت‌سازی production چگونه در مخزن Jooya برطرف یا به gate عملیاتی قابل‌اجرا تبدیل شد.

## 1. امنیت production secrets
- Radar اکنون در محیط‌های `prod/production/stage/staging` با `JWT_SECRET_KEY` ضعیف، placeholder یا کوتاه‌تر از ۳۲ کاراکتر fail-fast می‌کند.
- Compose دیگر credential پیش‌فرض Grafana (`admin/admin`) ندارد و `GRAFANA_ADMIN_USER` و `GRAFANA_ADMIN_PASSWORD` را اجباری می‌کند.
- Compose مقدار `JWT_SECRET_KEY` را با syntax اجباری Docker Compose دریافت می‌کند تا اجرای بدون secret معتبر شکست بخورد.

## 2. HA و DR
- Runbook رسمی HA/DR اضافه شد: PostgreSQL با PITR/WAL، MongoDB replica set، OpenSearch multi-node snapshots، Redis HA.
- این تغییر cluster واقعی production را داخل compose توسعه شبیه‌سازی نمی‌کند، اما baseline رسمی و قابل audit برای release readiness ایجاد می‌کند.

## 3. جلوگیری از database drift
- Crawler دیگر اجازه ندارد در production با `CRAWLER_AUTO_INIT_SCHEMA=true` بالا بیاید.
- در production باید Alembic مربوط به Radar تنها مرجع schema باشد و crawler با `CRAWLER_AUTO_INIT_SCHEMA=false` اجرا شود.
- تست regression برای این fail-fast اضافه شد.

## 4. rate limit local
- تنظیمات Radar دارای `RATE_LIMIT_BACKEND` و `REDIS_URL` شد.
- در production، backend حافظه‌ای رد می‌شود و Redis اجباری است تا limit در scale افقی بین replicaها مشترک باشد.
- Compose سرویس Redis healthchecked اضافه کرد.

## 5. integration CI
- workflow جدید GitHub Actions با PostgreSQL، MongoDB و OpenSearch واقعی اضافه شد.
- CI migrations، تست‌های backend منتخب و contract/build UI را اجرا می‌کند تا regression عملیاتی زودتر دیده شود.

## 6. compose bootstrap
- شبکه‌های external به bridge داخلی تبدیل شدند تا اجرای clean-room به ساخت دستی network وابسته نباشد.
- volume absolute OpenSearch با named volume جایگزین شد.

## 7. UI coverage / API contract
- CI جدید `npm run check:types` و `npm run build` را روی UI اجرا می‌کند؛ این کار drift بین OpenAPI contract و typeهای UI را gate می‌کند.

## 8. healthcheck کامل‌تر
- healthcheck برای PostgreSQL، MongoDB، Redis و Radar اضافه شد.
- dependencyهای Radar به healthy بودن PostgreSQL و Redis وابسته شد.

## 9. formal SLO/alerting
- فایل alert rules برای Prometheus اضافه شد و Prometheus آن را load می‌کند.
- runbook عملیاتی برای API errors، crawler failures و OpenSearch indexer failures اضافه شد.
- SLOهای اولیه availability، freshness و durability در runbook ثبت شدند.

## تست‌ها و بررسی‌ها
- `python -m pytest services/jooya_radar/test/test_config.py services/JooyaCrawler/tests/test_postgres_init.py -q` پاس شد: ۱۶ تست، ۱ warning مربوط به pytest config موجود.
- `python -m py_compile services/jooya_radar/radar/config.py services/JooyaCrawler/crawler/storage/postgres/postgres_init.py` پاس شد.
- `docker compose config` به دلیل نبود Docker CLI در محیط اجرا نشد.

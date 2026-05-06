# Data Retention Policy (Crawler + Radar)

## Scope
این سند سیاست retention و purge برای datasetهای اصلی Crawler/Radar را تعریف می‌کند.

## Mongo (Crawler)
- `pages`
  - نگهداری: `MONGO_PAGE_RETENTION_DAYS` (پیش‌فرض 90 روز) بر اساس `fetched_at` (TTL index).
  - آرشیو نرم: بعد از `MONGO_PAGE_ARCHIVE_AFTER_DAYS` روز، رکوردها فقط با `archived_at` قابل علامت‌گذاری و index هستند (مسیر آماده برای archive job).
- `metadata`
  - برای metadata عمومی (غیر fingerprint): نگهداری `MONGO_METADATA_RETENTION_DAYS` (پیش‌فرض 180 روز) با TTL روی `updated_at`.

## Fingerprint lifecycle (`kind=domain_block_fingerprint`)
- Retention hard cap: 180 روز (`MONGO_METADATA_RETENTION_DAYS`).
- Compaction: حذف آیتم‌های `recent_pages` قدیمی‌تر از `MONGO_METADATA_PURGE_INTERVAL_DAYS` (پیش‌فرض 7 روز).
- Window cap: حداکثر `MONGO_FINGERPRINT_RECENT_PAGES_CAP` (پیش‌فرض 256) آیتم با `$slice`.
- Purge rule: اگر domain update نشود، سند از مسیر retention عمومی خارج است اما compaction payload را کنترل می‌کند؛ عملیات purge نهایی با maintenance period باید روی مجموعه metadata برای domainهای غیرفعال اعمال شود.

## Postgres (Radar/Crawler jobs)
- `urls_frontier`
  - نگهداری terminal states (`DONE`,`FAILED`,`SKIPPED_ROBOTS`) تا `RADAR_FRONTIER_RETENTION_DAYS` (پیش‌فرض 30 روز).
  - purge توسط maintenance worker.
- `source_stats`
  - نگهداری snapshots تا `RADAR_STATS_RETENTION_DAYS` (پیش‌فرض 365 روز).
- `api_error_events`
  - نگهداری تا `RADAR_API_ERROR_EVENTS_RETENTION_DAYS` (پیش‌فرض 30 روز).

## Partition Strategy (Phase-2 پیشنهاد)
- برای `api_error_events` و در صورت رشد زیاد `urls_frontier`، partition ماهانه بر پایه `created_at/updated_at` پیشنهاد می‌شود.
- شرط مهاجرت: وقتی حجم purge ساعتی باعث افزایش lock/IO شود.

## SLA نگهداری dataset
| Dataset | SLA نگهداری | Cleanup Mechanism |
|---|---:|---|
| Mongo `pages` | 90 روز | TTL (`fetched_at`) |
| Mongo `metadata` (non-fingerprint) | 180 روز | TTL (`updated_at`) |
| Mongo `domain_block_fingerprint` | compact 7 روزه + cap 256 | in-place compaction + scheduled purge |
| Postgres `urls_frontier` terminal rows | 30 روز | maintenance worker delete |
| Postgres `source_stats` snapshots | 365 روز | maintenance worker delete |
| Postgres `api_error_events` | 30 روز | maintenance worker delete |

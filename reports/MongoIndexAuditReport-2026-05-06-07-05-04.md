# Mongo Index Audit Report

## Scope
- بررسی ایندکس‌های collection `pages` در JooyaCrawler.
- تعریف ایندکس‌های ترکیبی سازگار با queryهای «آخرین صفحات» و «فیلتر وضعیت + آخرین».
- تعریف مسیر rollback ایمن برای ایندکس‌های جدید.

## Query Patterns هدف
1. Latest pages:
```js
db.pages.find({}, {url:1, status_code:1, fetched_at:1}).sort({fetched_at:-1}).limit(N)
```
2. Latest pages by status:
```js
db.pages.find({status_code: X}, {url:1, status_code:1, fetched_at:1}).sort({fetched_at:-1}).limit(N)
```

## Desired Index Set (pages)
- `url_1` (unique)
- `ttl_pages_fetched_at` on `fetched_at`
- `idx_pages_archived_at` on `archived_at`
- `idx_pages_status_fetched_desc` on `(status_code ASC, fetched_at DESC)`
- `idx_pages_fetched_desc` on `(fetched_at DESC)`

## Why These Indexes
- `idx_pages_status_fetched_desc` باعث کاهش scan در queryهای فیلتر وضعیت + مرتب‌سازی نزولی زمان می‌شود.
- `idx_pages_fetched_desc` برای latest pages بدون filter استفاده می‌شود و sort را index-backed می‌کند.

## Audit Script
- Script: `services/JooyaCrawler/scripts/mongo_index_audit.py`
- خروجی: JSON شامل `missing`, `mismatched`, `unexpected` و `drop_candidates`.

## Rollback Plan (Safe Drop)
فقط ایندکس‌های جدید را drop کنید (در صورت وجود):
```js
db.pages.dropIndex("idx_pages_status_fetched_desc")
db.pages.dropIndex("idx_pages_fetched_desc")
```

نکات ایمنی:
- `url_1` و `ttl_pages_fetched_at` را drop نکنید.
- قبل از rollback، `db.pages.getIndexes()` را snapshot بگیرید.
- drop را در پنجره کم‌ترافیک انجام دهید.

## Success Criteria
- کاهش `totalDocsExamined` در explain queryهای بالا.
- نزدیک شدن نسبت `totalDocsExamined / nReturned` به 1.
- کاهش محسوس latency p95 برای endpointهای latest/filered-latest.

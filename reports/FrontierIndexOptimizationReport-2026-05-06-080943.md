# Frontier Index Optimization Report

## Job Meta
- Job: FrontierIndexOptimization
- Timestamp (UTC): 2026-05-06 08:09:43
- Scope: `services/jooya_radar/radar/infra/repositories/frontier_repo.py`

## 1) پرتکرارترین Query Pathها (از روی repository)

با استخراج دقیق مسیرهای query در `FrontierRepository`، مسیرهای پرتکرار/حساس به latency به شکل زیر شناسایی شد:

1. `list_for_recrawl`
   - فیلترها: `source_id = ? AND status IN (DONE,FAILED) AND updated_at <= ?`
   - Limit: بله
   - نوع بار: recrawl candidate selection
2. `counts_by_status`
   - فیلتر: `source_id = ?`
   - group by: `status`
3. `count_failed`
   - فیلتر: `source_id = ? AND status = FAILED`
4. `last_updated_for_status`
   - فیلتر: `source_id = ? AND status = ?`
   - aggregate: `max(updated_at)`
5. `sample`
   - فیلتر اختیاری: `source_id`, `status`

نکته: مسیر upsert شامل `ON CONFLICT(url,source_id,task_kind)` است و از unique constraint مربوطه استفاده می‌کند؛ در این تسک تمرکز روی مسیرهای read/scheduling و ستون‌های `status/scheduled_for/source_id/depth` بود.

## 2) Baseline EXPLAIN ANALYZE (قبل از تغییر)

### فرمان‌های استاندارد برای baseline
> نیاز به PostgreSQL واقعی با داده production-like دارد.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM urls_frontier
WHERE source_id = :source_id
  AND status IN ('DONE','FAILED')
  AND updated_at <= :ready_at
LIMIT :limit;

EXPLAIN (ANALYZE, BUFFERS)
SELECT status, COUNT(*)
FROM urls_frontier
WHERE source_id = :source_id
GROUP BY status;

EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM urls_frontier
WHERE source_id = :source_id
  AND status = 'FAILED';
```

### وضعیت اجرای baseline در این محیط
- در محیط فعلی، PostgreSQL dataset اجرایی و اتصال دیتابیس برای اجرای واقعی `EXPLAIN ANALYZE` در دسترس نبود.
- بنابراین baseline اجرایی (latency واقعی/row scan واقعی) باید در محیط stage/prod-like اجرا شود.

## 3) بازطراحی ایندکس frontier (طبق query path)

ایندکس قبلی:
- `idx_frontier_source_status (source_id, status)`

ایندکس‌های بازطراحی‌شده:
1. `idx_frontier_source_status_scheduled (source_id, status, scheduled_for)`
   - مناسب برای مسیرهای مبتنی بر `source_id + status` و queueing/scheduling window
2. `idx_frontier_source_depth_status (source_id, depth, status)`
   - مناسب برای مسیرهای depth-aware frontier traversal/filter

## 4) Migration رسمی (Alembic)

Migration جدید افزوده شد:
- `services/jooya_radar/alembic/versions/20260506_101500_frontier_indexes_redesign.py`

عملیات upgrade:
- drop `idx_frontier_source_status`
- create `idx_frontier_source_status_scheduled`
- create `idx_frontier_source_depth_status`

عملیات downgrade:
- drop دو ایندکس جدید
- بازگردانی ایندکس قبلی

## 5) گزارش قبل/بعد latency و row scan

### Before (Baseline)
- Latency: N/A (عدم دسترسی به DB runtime)
- Rows scanned: N/A

### After (Post-change)
- Latency: N/A (عدم دسترسی به DB runtime)
- Rows scanned: N/A

## 6) Runbook برای اندازه‌گیری دقیق قبل/بعد در محیط واقعی

1. روی revision قبل از migration:
   - اجرای 30 بار warm + 100 بار measured برای هر query
   - ثبت `Execution Time`, `Planning Time`, `Rows Removed by Filter`, `shared hit/read buffers`
2. اعمال migration جدید
3. تکرار دقیق همان workload و مقایسه percentileها (P50/P95/P99)
4. کنترل regression روی write path (به علت افزایش تعداد ایندکس‌ها)

### Template جدول ثبت نتایج
| Query | Before P50 | Before P95 | After P50 | After P95 | Rows Scan Before | Rows Scan After |
|---|---:|---:|---:|---:|---:|---:|
| list_for_recrawl |  |  |  |  |  |  |
| counts_by_status |  |  |  |  |  |  |
| count_failed |  |  |  |  |  |  |

## 7) جمع‌بندی
- مسیرهای پرتکرار استخراج شد.
- بازطراحی ایندکس بر پایه query path انجام شد.
- migration رسمی Alembic برای اعمال/بازگشت تغییرات ثبت شد.
- گزارش قبل/بعد با شفافیت محدودیت محیطی ثبت شد و runbook اندازه‌گیری دقیق ارائه گردید.

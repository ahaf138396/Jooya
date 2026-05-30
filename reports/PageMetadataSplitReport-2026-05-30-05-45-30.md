# PageMetadataSplitReport

- تاریخ/زمان اجرا: 2026-05-30 05:45:30 UTC
- محدوده کار: تفکیک مدل `PageMetadata` در سرویس Crawler، اصلاح مسیرهای نوشتن، افزودن مهاجرت Radar/Alembic، و به‌روزرسانی تست‌های مرتبط.

## خلاصه تغییرات

1. مدل `PageMetadata` به یک مدل core سبک تبدیل شد که فقط داده‌های هویتی، کلیدهای dedup و فلگ‌های routing/indexability را نگه می‌دارد.
2. مدل جدید `PageMetadataAnalytics` به‌صورت one-to-one به `PageMetadata` اضافه شد تا متریک‌های سنگین و پرتغییر کیفیت، زبان، spam، طول محتوا، نسبت‌ها و JSON payloadها در جدول جداگانه ذخیره شوند.
3. مسیر نوشتن در `worker.py` به دو write مجزا تقسیم شد:
   - یک `PageMetadata.update_or_create(...)` کوچک برای core.
   - یک `PageMetadataAnalytics.update_or_create(...)` برای analytics.
4. helper راه‌اندازی PostgreSQL برای compatibility window بازطراحی شد تا روی دیتابیس‌های legacy بدون اجرای Alembic نیز:
   - ستون‌های core موردنیاز را قبل از schema generation تضمین کند؛
   - جدول analytics را به‌صورت idempotent بسازد؛
   - داده‌های analytics موجود در جدول قدیمی `page_metadata` را backfill کند؛
   - ستون‌های legacy را برای rollback/readers قدیمی حذف نکند.
5. یک migration جدید Radar/Alembic اضافه شد که جدول `page_metadata_analytics` را می‌سازد، backfill انجام می‌دهد، indexهای query-path جدید core را ایجاد می‌کند و indexهای legacy تحلیلی/کم‌ارزش را حذف می‌کند.
6. تست‌های recrawl و PostgreSQL init برای قرارداد جدید core/analytics به‌روزرسانی شدند.

## جزئیات طراحی

### Core table: `page_metadata`

فیلدهای باقی‌مانده در core:

- identity: `id`, `page`
- routing/indexability: `canonical_url`, `extractor_version`, `is_feed`, `is_feed_hint_by_url`, `is_feed_detected_by_content`, `document_kind_detected`, `is_feed_or_category`, `skip_indexing`
- dedup-critical: `hash_text`, `hash_html`, `near_dup_fingerprint`, `page_domain`, `source_id`, `is_exact_duplicate`, `is_near_duplicate`, `duplicate_of_page_id`

indexهای core محدود به مسیرهای جست‌وجوی واقعی شدند:

- hash exact lookup
- hash html lookup
- duplicate-of lookup
- `(page_domain, source_id, hash_text)` برای exact duplicate lookup
- `(page_domain, source_id, near_dup_fingerprint)` برای near duplicate candidate lookup
- `(skip_indexing, is_exact_duplicate, is_near_duplicate)` برای indexability/duplicate-state paths

### Analytics table: `page_metadata_analytics`

فیلدهای منتقل‌شده به analytics:

- طول‌ها و شمارنده‌ها: `html_length`, `text_length`, `link_count`, `word_count`, `longest_block`
- کیفیت/استخراج: `content_score`, `content_quality`, `quality_confidence`, `extraction_method`
- نسبت‌ها و سیگنال‌های volatile: `link_density`, `short_word_ratio`, `repetition_penalty`, `unique_word_ratio`, `unique_word_ratio_norm`, `unique_word_ratio_raw`, `boilerplate_ratio`, `near_dup_score`
- زبان: `language`, `language_confidence`, `language_token_purity`, `language_script_consistency`, `language_gate_triggered`
- spam: `spam_score`, `spam_flags`, `spam_gate_triggered`
- JSON/payload: `keywords`, `spam_flags`

برای analytics عمداً index عمومی روی همه ستون‌ها تعریف نشد تا هزینه نوشتن recrawl و maintenance پایین بماند.

## بررسی مسیر نوشتن Worker

قبلاً recrawl با یک `PageMetadata.update_or_create(...)` تمام فیلدهای سنگین و سبک را در یک row بازنویسی می‌کرد. اکنون core و analytics جدا شده‌اند؛ بنابراین تغییرات پرتکرار کیفیت/زبان/spam باعث بازنویسی row اصلی dedup/routing نمی‌شود و خواندن‌های hot-path duplicate detection روی row کوچک‌تر انجام می‌شوند.

## Migration و compatibility window

فایل Alembic جدید:

- `services/jooya_radar/alembic/versions/20260530_120000_split_page_metadata_analytics.py`

رفتار upgrade:

1. ساخت جدول `page_metadata_analytics` با FK یکتای `metadata_id` به `page_metadata.id`.
2. backfill داده‌های موجود از ستون‌های legacy جدول `page_metadata`.
3. ساخت indexهای query-path core.
4. حذف indexهای legacy تحلیلی/کم‌استفاده از core.
5. عدم حذف ستون‌های legacy در `page_metadata` برای compatibility window و rollback readers.

رفتار downgrade:

1. حذف indexهای composite جدید.
2. حذف جدول analytics.
3. ستون‌های legacy چون در upgrade حذف نشده‌اند، همچنان در `page_metadata` باقی می‌مانند.

## تست‌ها و نتایج

### تست‌های هدفمند مرتبط با تغییر

دستور زیر با موفقیت کامل اجرا شد:

```bash
pytest -q services/JooyaCrawler/tests/test_postgres_init.py services/JooyaCrawler/tests/test_worker_recrawl.py
```

نتیجه: `11 passed`.

### اجرای کل تست‌های Crawler

دستور زیر اجرا شد:

```bash
pytest -q services/JooyaCrawler/tests
```

نتیجه: `136 passed, 7 failed`.

شکست‌های مشاهده‌شده مربوط به قراردادها/تست‌های موجود در بخش‌های دیگر بودند و به تغییر split metadata وابسته نبودند:

- `test_decision_engine.py`: انتظار نسخه/کیفیت قدیمی decision (`decision:v3`) در برابر خروجی فعلی (`decision:v5`) و اختلاف threshold.
- `test_html_extractor.py`: انتظار newline در خروجی extractor.
- `test_robots.py`: تست `not await handler.is_allowed(...)` در حالی که تابع object نتیجه برمی‌گرداند.
- `test_worker_xml_processing.py`: شکست مسیر XML به‌دلیل dummy robots/queue ناقص در تست و error handling.

## فایل‌های تغییرکرده

- `services/JooyaCrawler/crawler/storage/models/page_metadata_model.py`
- `services/JooyaCrawler/crawler/storage/models/__init__.py`
- `services/JooyaCrawler/crawler/worker.py`
- `services/JooyaCrawler/crawler/storage/postgres/postgres_init.py`
- `services/JooyaCrawler/tests/test_postgres_init.py`
- `services/JooyaCrawler/tests/test_worker_recrawl.py`
- `services/jooya_radar/alembic/versions/20260530_120000_split_page_metadata_analytics.py`
- `reports/PageMetadataSplitReport-2026-05-30-05-45-30.md`

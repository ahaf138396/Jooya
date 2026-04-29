# PostgresSpamColumnsReport

## DateTime (UTC)
2026-04-29 10:35:00

## مسئله
در زمان startup سرویس Crawler، مرحله `Tortoise.generate_schemas(safe=True)` با خطای `UndefinedColumnError: column "spam_score" does not exist` متوقف می‌شد.

## ریشه‌یابی دقیق
1. مدل `PageMetadata` ستون `spam_score` را با `index=True` تعریف کرده است.
2. وقتی دیتابیس قدیمی باشد و این ستون‌ها وجود نداشته باشند، `generate_schemas(safe=True)` جدول موجود را alter نمی‌کند اما همچنان تلاش می‌کند ایندکس‌های مدل را بسازد.
3. ساخت ایندکس روی ستونی که هنوز وجود ندارد باعث توقف کامل startup می‌شود.

## اصلاح اعمال‌شده
در `crawler/storage/postgres/postgres_init.py` لیست backfill ستون‌های additive گسترش داده شد تا قبل از `generate_schemas` ستون‌های جدید spam نیز idempotent ایجاد شوند:
- `spam_score DOUBLE PRECISION`
- `spam_flags JSONB`
- `spam_gate_triggered BOOLEAN NOT NULL DEFAULT FALSE`

## دلیل انتخاب این روش
- کاملاً additive و امن برای production.
- idempotent با `ADD COLUMN IF NOT EXISTS`.
- هم خطای فعلی (`spam_score`) را رفع می‌کند و هم از خطاهای بعدی write/index برای ستون‌های spam جلوگیری می‌کند.

## اعتبارسنجی
- تست واحد `test_ensure_page_metadata_columns_executes_additive_alters` به‌روزرسانی شد تا تعداد و وجود ستون‌های جدید را assert کند.

## نتیجه
با این اصلاح، startup روی دیتابیس‌های legacy که `page_metadata` از قبل دارند ولی ستون‌های spam را ندارند، نباید در مرحله schema generation شکست بخورد.

# Redis Streams Queue Adapter Report

## زمان اجرا
- تاریخ و ساعت UTC: 2026-08-13 09:10:51
- محدوده تغییر: `services/JooyaCrawler`

## خلاصه فنی
در این تغییر، زیرساخت پایه صف Redis Streams برای JooyaCrawler اضافه شد. تمرکز روی قرارداد داده پایدار، عملیات Producer/Consumer، تایید پردازش، بازیابی پیام‌های Pending و انتقال پیام‌های سمی به DLQ بوده است.

## جزئیات پیاده‌سازی

### قرارداد پیام
- فایل `crawler/schemas/messages.py` اضافه شد.
- مدل `CrawlTaskMessage` شامل شناسه تسک، URL، دامنه، عمق، اولویت، تعداد retry، زمان‌بندی، metadata و زمان ایجاد است.
- متد `to_redis_dict` پیام را در فیلد رشته‌ای `payload` برای Redis Stream ذخیره می‌کند.
- متد `from_redis_dict` هم داده‌های bytes و هم str را پشتیبانی می‌کند تا با تنظیمات مختلف redis-py سازگار باشد.

### آداپتور Redis Streams
- فایل `crawler/queues/redis_streams_queue_adapter.py` اضافه شد.
- `ensure_consumer_group` با `XGROUP CREATE` و `mkstream=True` گروه مصرف‌کننده را idempotent ایجاد می‌کند و خطای `BUSYGROUP` را نادیده می‌گیرد.
- `enqueue` با `XADD` پیام را به stream اضافه می‌کند و شناسه پیام را به str تبدیل می‌کند.
- `dequeue` با `XREADGROUP` پیام‌های جدید را برای consumer group دریافت و به `CrawlTaskMessage` تبدیل می‌کند.
- `ack` با `XACK` پیام موفق را از Pending Entries List پاک می‌کند.
- `claim_pending_tasks` با `XPENDING RANGE` پیام‌های stale را پیدا، با `XCLAIM` مالکیت را منتقل، و `retry_count` را برای پردازش مجدد افزایش می‌دهد.
- `move_to_dlq` metadata خطا را ثبت، پیام را به stream DLQ منتقل، و پیام اصلی را ACK می‌کند.

## تست‌ها
- فایل `tests/test_redis_streams_queue_adapter.py` اضافه شد.
- تست‌ها بدون Redis واقعی و با fake async Redis اجرا می‌شوند.
- پوشش تست شامل round-trip قرارداد پیام، enqueue، dequeue، ack، claim pending و DLQ است.

## نتیجه
فازهای پایه، ACK/Recovery و DLQ برای آداپتور Redis Streams در سطح واحد آماده شده‌اند. گام بعدی می‌تواند سیم‌کشی تدریجی این آداپتور در مسیرهای عملیاتی Radar/Crawler با feature flag و تست یکپارچگی Redis واقعی باشد.

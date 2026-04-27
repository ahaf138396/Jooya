# گزارش تغییرات Trace ID در سرویس Radar

تاریخ: 2026-04-21 (UTC)

## درخواست
- تولید `trace_id` در ابتدای هر request
- اتصال به `request.state.trace_id`
- بازگردانی `trace_id` در `ErrorResponse` های exception handler
- افزودن `trace_id` به لاگ ساختاریافته
- اعتبارسنجی و reuse هدر `X-Trace-Id`

## تغییرات اعمال‌شده
1. **Middleware در `main.py`**
   - در ابتدای middleware مقدار `request.state.trace_id` ست می‌شود.
   - اگر هدر `X-Trace-Id` معتبر (UUID) باشد همان reuse می‌شود.
   - اگر هدر نامعتبر/ناموجود باشد مقدار جدید با `uuid.uuid4()` ساخته می‌شود.

2. **توابع کمکی trace_id**
   - تابع `_validated_incoming_trace_id` برای اعتبارسنجی UUID اضافه شد.
   - تابع `_get_trace_id` اولویت را به `request.state.trace_id` می‌دهد.

3. **Exception handlerها**
   - مسیرهای خطا به صورت یکپارچه `trace_id` را از request/state استخراج و در payload برمی‌گردانند.

4. **Structured Logging**
   - فرمت لاگ به `trace_id=%(trace_id)s` مجهز شد.
   - برای جلوگیری از خطای formatter در لاگ‌هایی که `trace_id` ندارند، formatter با default مقدار `-` تنظیم شد.
   - در لاگ‌های middleware و exceptionها `trace_id` داخل `extra` ارسال می‌شود.

5. **تست‌ها**
   - فایل تست جدید برای بررسی:
     - تولید `trace_id` و attach به `request.state`
     - reuse هدر معتبر `X-Trace-Id`
     - fallback به `uuid4` در هدر نامعتبر

## نتیجه اجرای تست
- `pytest -q test/test_trace_id_middleware.py` => **3 passed**

## یادداشت دقت‌سنجی
- مسیر 404 پیش‌فرض FastAPI ممکن است از handler داخلی خود فریم‌ورک استفاده کند و لزوماً از handler سفارشی شما عبور نکند؛
  بنابراین در تست‌ها endpoint اختصاصی که `HTTPException` پرتاب می‌کند اضافه شد تا رفتار handler سفارشی به‌صورت دقیق سنجیده شود.

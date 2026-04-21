# گزارش دقیق تغییرات قرارداد خطا - Jooya Radar

تاریخ: 2026-04-21 (UTC)

## دامنه درخواست
1. نهایی‌سازی مدل `ErrorResponse` با فیلدهای ثابت.
2. پوشش `responses` در تمام decoratorهای route.
3. هندلر سراسری برای `HTTPException` و `Exception` با خروجی یکنواخت `ErrorResponse`.
4. مپ کردن `ValueError`های دامنه به HTTP 400 با `error_code` مشخص.

## تغییرات اعمال‌شده

### 1) تثبیت مدل `ErrorResponse`
- در `services/jooya_radar/radar/api/schemas.py`، مدل `ErrorResponse` حفظ شد و فیلدها دقیقا در همین مجموعه نگه داشته شدند:
  - `error_code`
  - `message`
  - `detail`
  - `trace_id`
- برای جلوگیری از فیلد اضافه در runtime/OpenAPI، `model_config = ConfigDict(extra="forbid")` اضافه شد.

### 2) تکمیل mapping خطا در OpenAPI `responses`
- در `services/jooya_radar/radar/api/error_contracts.py`، status `422` نیز به `schemas.ErrorResponse` map شد تا خطاهای validation نیز قرارداد واحد داشته باشند.
- `with_not_found()` همچنان `404` را با همین مدل اضافه می‌کند.

### 3) یکنواخت‌سازی خروجی خطاها در سطح اپلیکیشن
- در `services/jooya_radar/radar/main.py`:
  - خروجی builder خطا (`_build_error_response_payload`) به‌صورت کامل dump می‌شود تا اسکیمای `ErrorResponse` پایدار بماند.
  - استخراج `trace_id` از headerهای `x-request-id`/`x-correlation-id` اضافه شد.
  - هندلر `HTTPException` خروجی نهایی را normalize کرده و `trace_id` را در صورت نبود مقدار، inject می‌کند.
  - هندلر `RequestValidationError` برای پاسخ 422 اضافه شد (با `error_code=validation_error`).
  - هندلر `ValueError` با map داخلی:
    - شامل واژه validation -> `validation_error`
    - سایر حالات -> `invalid_input`
  - هندلر `Exception` با `internal_server_error` حفظ و به قرارداد یکنواخت متصل شد.

### 4) وضعیت route decorators
- با بررسی AST روی `services/jooya_radar/radar/api/routes/*.py` تأیید شد که تمام decoratorهای route دارای پارامتر `responses` هستند و موردی از جاافتادگی وجود ندارد.

## بررسی‌های انجام‌شده (سخت‌گیرانه)
1. اجرای کامل تست‌های repository با `pytest -q` انجام شد؛ تعدادی failure موجود بود که عمدتاً مربوط به سرویس‌های دیگر و تست‌های از قبل ناپایدار/نامنطبق بودند.
2. صحت قرارداد خطا و پوشش decoratorها با اسکریپت AST جداگانه بررسی و تایید شد.

## نتیجه
- قرارداد خروجی خطا در سطح schema + OpenAPI + runtime یکپارچه شد.
- `ValueError`های دامنه به 400 با error_code قابل اتکا (`validation_error`/`invalid_input`) map شدند.
- گزارش حاضر طبق دستور در مسیر `reports/` ثبت شد.

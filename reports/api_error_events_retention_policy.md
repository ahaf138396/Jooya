# API Error Events Retention Policy (Radar)

## Scope

این سیاست برای جدول `api_error_events` در سرویس `jooya_radar` اعمال می‌شود.

## Data stored

برای هر خطای HTTP در بازه `4xx/5xx` یک رکورد شامل فیلدهای زیر ذخیره می‌شود:

- `trace_id`
- `path`
- `method`
- `status_code`
- `error_code`
- `message` (نسخه sanitize شده از پیام/جزئیات خطا)
- `created_at`

## Privacy / Security controls

- پیش از ذخیره، `detail` sanitize می‌شود.
- کلیدهای حساس مثل `password`, `token`, `authorization`, `cookie`, `email`, `phone`, `ssn` حذف/ردکت می‌شوند.
- الگوهای شناخته‌شده secrets و ایمیل در متن پیام نیز ردکت می‌شوند.
- از ذخیره مستقیم payload خام خطا خودداری می‌شود.

## Retention window

- بازه نگه‌داری: **۳۰ روز**
- در هر ثبت خطا، رکوردهای قدیمی‌تر از ۳۰ روز purge می‌شوند.

## Operational note

در صورت خطای دیتابیس هنگام ثبت رویداد خطا، پاسخ API مختل نمی‌شود و فقط یک warning در لاگ ثبت می‌گردد.

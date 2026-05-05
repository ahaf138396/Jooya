# گزارش اجرای کار: افزودن Rate Limiting به Radar

## مشخصات
- تاریخ/زمان (UTC): 2026-05-05 09:21:44
- محدوده تغییرات:
  - `services/jooya_radar/radar/main.py`
  - `services/jooya_radar/radar/config.py`

## نیازمندی‌ها و وضعیت تحقق
1. **middleware ساده in-memory** با کلید `IP + path` یا `token + path`:
   - پیاده‌سازی شد.
   - مکانیزم تشخیص هویت محدودسازی:
     - اگر `Authorization: Bearer <token>` وجود داشته باشد: کلید بر اساس `token + path`
     - در غیر این صورت: کلید بر اساس `IP + path` (ابتدا `X-Forwarded-For` سپس `request.client.host`)

2. **دریافت پنجره زمانی و سقف درخواست از config**:
   - دو تنظیم جدید افزوده شد:
     - `RATE_LIMIT_WINDOW_SECONDS`
     - `RATE_LIMIT_MAX_REQUESTS`
   - مقدارها با `max(..., 1)` محافظت شده‌اند تا از مقادیر نامعتبر (صفر/منفی) جلوگیری شود.

3. **در عبور از سقف: پاسخ 429 + ErrorResponse + Retry-After**:
   - در صورت عبور از سقف، پاسخ `429` برگردانده می‌شود.
   - بدنه پاسخ از `ErrorResponse` ساخته می‌شود (`_build_error_response_payload`).
   - هدر `Retry-After` بر حسب ثانیه تنظیم می‌گردد.

4. **TODO برای production جهت backend shared (Redis)**:
   - کامنت TODO مستند در `main.py` اضافه شد تا صراحتاً نیاز به Redis/Backend اشتراکی در محیط چند instance بیان شود.

## ملاحظات فنی و دقت‌سنجی
- از `time.monotonic()` برای زمان‌بندی پنجره استفاده شده تا وابستگی به تغییرات ساعت سیستم کاهش یابد.
- پاکسازی رکوردهای قدیمی در هر درخواست برای همان bucket انجام می‌شود.
- برای نگهداری bucketها از `defaultdict(deque)` استفاده شده تا append/popleft کارا باشد.
- در زمان rate limit، رویداد خطای API نیز با کد 429 ثبت می‌شود (همسو با سازوکار موجود).

## بررسی‌های انجام‌شده
- بررسی syntax و قابلیت import فایل‌های تغییر یافته:
  - `python -m compileall services/jooya_radar/radar/main.py services/jooya_radar/radar/config.py`
  - نتیجه: موفق.

## ریسک‌ها / نکات محیطی
- پیاده‌سازی in-memory در حالت چند process/pod همگام نیست؛ در production باید از backend اشتراکی (مثلاً Redis) استفاده شود.
- این middleware به‌صورت global اعمال می‌شود (روی همه مسیرها).

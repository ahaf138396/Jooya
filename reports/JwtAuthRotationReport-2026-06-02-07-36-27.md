# JwtAuthRotationReport - 2026-06-02 07:36:27 UTC

## هدف کار
پیاده‌سازی و بازبینی دقیق مهاجرت احراز هویت Jooya Radar از اتکای middleware سطحی/توکن ثابت به الگوی JWT مبتنی بر dependency در FastAPI، همراه با ذخیره‌سازی امن refresh token و token rotation.

## تغییرات کلیدی

### 1. تنظیمات احراز هویت
- تنظیمات JWT در `services/jooya_radar/radar/config.py` تکمیل و قابل پیکربندی شدند:
  - `JWT_SECRET_KEY`
  - `JWT_ALGORITHM`
  - `JWT_ACCESS_TTL_MINUTES`
  - `JWT_REFRESH_TTL_DAYS`
  - `JWT_ISSUER`
  - `JWT_AUDIENCE`
  - `JWT_REFRESH_ROTATION_ENABLED`
  - `JWT_REFRESH_REUSE_GRACE_SECONDS`
  - `JWT_REFRESH_REVOKE_ALL_ON_REUSE`
- تنظیم قدیمی `RADAR_ADMIN_TOKEN` حذف شد تا وابستگی به توکن ثابت باقی نماند.

### 2. ماژول JWT و claims
- ماژول `radar/api/auth/tokens.py` بازنویسی شد تا موارد زیر را پوشش دهد:
  - صدور access token
  - صدور refresh token
  - صدور token pair
  - hash امن refresh token با HMAC-SHA256 و کلید `JWT_SECRET_KEY`
  - اعتبارسنجی signature، header algorithm/type، `exp`، `nbf`، `iss`، `aud`، `token_type` و claimهای اجباری
  - استخراج claimهای typed شامل `sub`, `role`, `token_type`, `jti`
- خطاهای token با پاسخ 401 کنترل می‌شوند و JSON/base64 خراب نیز به‌صورت امن رد می‌شود.

### 3. endpointهای auth
- endpointهای زیر فعال و در OpenAPI contract منعکس شدند:
  - `POST /api/radar/v1/auth/login`
  - `POST /api/radar/v1/auth/refresh`
  - `POST /api/radar/v1/auth/logout`
- `logout` اکنون response model مشخص (`AuthStatusResponse`) دارد.

### 4. حذف middleware احراز هویت سطحی
- middleware قبلی که فقط وجود header bearer را بررسی می‌کرد حذف شد.
- حفاظت API اکنون از طریق dependencyهای FastAPI انجام می‌شود:
  - `require_authenticated_user`
  - `require_role("admin")`

### 5. ذخیره‌سازی امن refresh token
- refresh tokenها به‌صورت plaintext ذخیره نمی‌شوند.
- storage شامل `jti`, `user_id`, `token_hash`, `expires_at`, `revoked_at` است.
- repository برای lookup فعال اکنون علاوه بر `revoked_at`، انقضای DB (`expires_at`) را نیز کنترل می‌کند.

### 6. Token rotation و reuse handling
- هر refresh موفق، refresh token قبلی را revoke می‌کند و token جدید صادر می‌کند.
- در صورت reuse یا mismatch hash، در صورت فعال بودن `JWT_REFRESH_REVOKE_ALL_ON_REUSE`، همه refresh tokenهای کاربر revoke می‌شوند.
- refresh برای کاربر غیرفعال/ناموجود رد و token مربوط revoke می‌شود.

### 7. قرارداد API و تست‌ها
- OpenAPI contract در مسیرهای زیر regenerate شد:
  - `contracts/api/v1/openapi.json`
  - `services/jooya_radar_ui/contracts/api/v1/openapi.json`
- تست‌های auth/config/scheduler با مدل dependency-based auth هماهنگ شدند.

## بررسی‌های انجام‌شده

### اجرای هدفمند
```bash
PYTHONPATH=services/jooya_radar pytest -q services/jooya_radar/test/test_admin_auth_middleware.py services/jooya_radar/test/test_config.py services/jooya_radar/test/test_scheduler_api_dependencies.py
```
نتیجه: `16 passed, 1 warning`

### اجرای کامل تست‌های Radar
```bash
PYTHONPATH=services/jooya_radar pytest -q services/jooya_radar/test
```
نتیجه: `71 passed, 1 warning`

### تولید OpenAPI
```bash
DATABASE_URL='sqlite+pysqlite:///:memory:' PYTHONPATH=services/jooya_radar python - <<'PY'
import json
from pathlib import Path
from radar.main import create_app

schema = create_app().openapi()
for target in [Path('contracts/api/v1/openapi.json'), Path('services/jooya_radar_ui/contracts/api/v1/openapi.json')]:
    target.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
PY
```
نتیجه: موفق؛ مسیرهای auth در contract ثبت شدند.

## ریسک‌ها و نکات تکمیلی
- پیاده‌سازی فعلی فقط `HS256` را پشتیبانی می‌کند؛ اگر الگوریتم دیگری در آینده نیاز شود باید بخش signing/verification توسعه پیدا کند.
- `JWT_REFRESH_ROTATION_ENABLED` و `JWT_REFRESH_REUSE_GRACE_SECONDS` به‌عنوان تنظیمات سیاست rotation موجودند، اما مسیر refresh فعلی برای رعایت الزام امنیتی این کار، همیشه refresh token قبلی را revoke می‌کند.
- سیاست عملیاتی فعلی replay/reuse را سخت‌گیرانه رد می‌کند و در صورت فعال بودن `JWT_REFRESH_REVOKE_ALL_ON_REUSE` همه tokenهای کاربر را revoke می‌کند.
- rate limiting فعلی همچنان in-memory است و برای production چند replica بهتر است به backend مشترک مثل Redis منتقل شود.

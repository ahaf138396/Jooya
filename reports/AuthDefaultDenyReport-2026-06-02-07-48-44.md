# AuthDefaultDenyReport-2026-06-02-07-48-44

## خلاصه اجرایی
در این تغییر، مدل محافظت API رادار از حالت «انتخاب چند مسیر محافظت‌شده» به مدل امن‌تر «محافظت پیش‌فرض برای کل `/api/radar/v1/**` با فهرست معافیت صریح» منتقل شد. هدف اصلی این بود که اگر route جدیدی در آینده زیر prefix اصلی API اضافه شود، بدون نیاز به یادآوری دستی، به‌صورت خودکار نیازمند bearer access token باشد.

## دامنه تغییر
- مسیر پایه API: `/api/radar/v1`
- سیاست جدید: default-deny/default-auth برای همه مسیرهای زیر prefix API
- تنظیم جدید: `AUTH_EXEMPT_PATHS`
- محافظت role-based: تداوم/تثبیت `require_role("admin")` برای routerهای حساس scheduler و debug
- تست‌ها: پوشش مسیرهای عمومی، مسیرهای محافظت‌شده، custom exemption و سازگاری endpointهای scheduler

## جزئیات پیاده‌سازی

### 1. جایگزینی تنظیمات مسیرهای محافظت‌شده با فهرست معافیت صریح
در `Settings` فیلد جدید `auth_exempt_paths` با alias محیطی `AUTH_EXEMPT_PATHS` اضافه شد. مقدار پیش‌فرض، فقط مسیرهای عمومی ضروری را معاف می‌کند:

- `healthz`
- `auth/login`
- `auth/refresh`
- `auth/logout`
- `/contracts/api/v1/openapi.json`

Resolver جدید `resolved_auth_exempt_paths` نیز اضافه شد تا ورودی‌ها را به مسیرهای absolute تبدیل کند. این resolver از موارد زیر پشتیبانی می‌کند:

- مسیر relative نسبت به `/api/radar/v1` مثل `healthz`
- مسیر absolute مثل `/contracts/api/v1/openapi.json`
- prefix glob با suffix `/**` مثل `debug/public/**`

### 2. محافظت پیش‌فرض کل Radar API
Dependency جدید `require_authenticated_api_user` اضافه شد و در سطح `FastAPI(..., dependencies=[...])` اعمال گردید. این dependency فقط برای مسیرهای زیر `/api/radar/v1` enforce می‌کند و برای مسیرهای خارج از این prefix مثل `/` یا openapi contract خارج از API prefix، احراز هویت اعمال نمی‌کند مگر اینکه route خودش dependency جداگانه داشته باشد.

رفتار جدید:

- اگر مسیر زیر `/api/radar/v1` باشد و در `AUTH_EXEMPT_PATHS` نباشد، bearer access token الزامی است.
- اگر مسیر در exemption باشد، بدون access token قابل دسترسی است.
- اگر مسیر خارج از prefix اصلی API باشد، توسط gate پیش‌فرض Radar API محافظت نمی‌شود.

### 3. تغییر ساختار include routerها در `create_app`
به‌جای ساخت router جداگانه با نام protected فقط برای چند route، اکنون یک `api_router` واحد زیر `API_PREFIX` ساخته می‌شود و همه routerهای Radar داخل آن include می‌شوند. به این ترتیب dependency سراسری app، routeهای فعلی و routeهای آینده را به‌صورت یکپارچه پوشش می‌دهد.

### 4. role-based guard برای endpointهای حساس
Routerهای حساس موجود برای scheduler و debug همچنان با dependency زیر محافظت می‌شوند:

```python
Depends(require_role("admin"))
```

بنابراین این endpointها دو لایه کنترل دارند:

1. access token معتبر برای ورود به API protected
2. role `admin` برای عملیات حساس scheduler/debug

### 5. اصلاح تست‌ها
تست‌ها برای مدل default-auth به‌روزرسانی شدند:

- login/health/openapi public باقی می‌مانند.
- `readyz` برخلاف `healthz` به‌صورت پیش‌فرض protected است.
- viewer token برای scheduler به 403 می‌رسد.
- custom `AUTH_EXEMPT_PATHS` می‌تواند exemptionها را محدودتر کند؛ مثلاً وقتی فقط `auth/login` معاف است، `healthz` هم protected می‌شود.
- تست‌های force-recrawl با dependency جدید app-level هماهنگ شدند.
- تست config برای normalize شدن relative/absolute/glob exemptionها اضافه شد.

## ارزیابی امنیتی

### نقاط قوت پس از تغییر
- routeهای جدید زیر `/api/radar/v1` به‌صورت خودکار محافظت می‌شوند.
- whitelist صریح public paths ریسک فراموشی در زمان اضافه کردن route جدید را کاهش می‌دهد.
- endpointهای عملیاتی حساس scheduler/debug علاوه بر authentication، authorization مبتنی بر role دارند.
- تنظیم exemption از environment قابل کنترل است و default آن حداقلی نگه داشته شده است.

### ریسک‌های باقی‌مانده / نکات عملیاتی
- در production باید مقدار `AUTH_EXEMPT_PATHS` با دقت نگهداری شود و wildcardهای بزرگ مثل `/api/radar/v1/**` استفاده نشوند.
- `auth/logout` به دلیل طراحی فعلی که refresh token را در body می‌گیرد، در default exemption باقی ماند؛ اگر در آینده logout به access token هم نیاز داشته باشد، می‌توان آن را از exemption حذف کرد.
- `readyz` اکنون protected است؛ اگر load balancer یا orchestrator به readiness بدون auth نیاز داشته باشد، باید `readyz` صراحتاً به `AUTH_EXEMPT_PATHS` اضافه شود.

## تست‌های اجراشده

```bash
PYTHONPATH=services/jooya_radar pytest -q services/jooya_radar/test/test_admin_auth_middleware.py services/jooya_radar/test/test_scheduler_api_dependencies.py services/jooya_radar/test/test_scheduler_force_recrawl_api.py services/jooya_radar/test/test_config.py
```

نتیجه: `21 passed, 1 warning`

```bash
PYTHONPATH=services/jooya_radar pytest -q services/jooya_radar/test
```

نتیجه: `74 passed, 1 warning`

هشدار مشاهده‌شده مربوط به `StarletteDeprecationWarning` در `fastapi.testclient` است و خطای تستی محسوب نمی‌شود.

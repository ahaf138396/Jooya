# گزارش فعالیت مدل‌های پاسخ (Response Models)

این گزارش خلاصه تغییرات مربوط به یکپارچه‌سازی قرارداد پاسخ‌های API در سرویس `jooya_radar` است.

## 1) لیست endpointهای اصلاح‌شده

> مبنای این لیست، endpointهایی است که اکنون `response_model` مشخص دارند و قرارداد خطا (`responses`) را از `ERROR_RESPONSES` یا `with_not_found()` دریافت می‌کنند.

### گروه Sources
- `POST /api/radar/v1/sources`
- `GET /api/radar/v1/sources`
- `GET /api/radar/v1/sources/{source_id}`
- `PATCH /api/radar/v1/sources/{source_id}`
- `POST /api/radar/v1/sources/{source_id}/enable`
- `POST /api/radar/v1/sources/{source_id}/disable`
- `POST /api/radar/v1/sources/{source_id}/reschedule-seeds`
- `GET /api/radar/v1/sources/{source_id}/stats`

### گروه Discovery
- `POST /api/radar/v1/discovery/{source_id}/sitemap/refresh`
- `POST /api/radar/v1/discovery/{source_id}/seed/refresh`
- `POST /api/radar/v1/discovery/validate-url`

### گروه Scheduler
- `POST /api/radar/v1/scheduler/run-once`
- `POST /api/radar/v1/scheduler/source/{source_id}/force-recrawl`

### گروه Stats
- `GET /api/radar/v1/stats/sources`

### گروه Health
- `GET /api/radar/v1/healthz`
- `GET /api/radar/v1/readyz`

### گروه Debug
- `GET /api/radar/v1/debug/frontier/sample`

### Root
- `GET /`

## 2) مدل‌های جدید اضافه‌شده

مدل‌های پاسخ و کمکی فعلی که قرارداد API را استاندارد می‌کنند:

- `SourceListResponse`
- `SchedulerRunResponse`
- `ScheduledCountResponse`
- `DiscoveryRefreshResponse`
- `HealthResponse`
- `ReadyResponse`
- `RootResponse`
- `ValidationRequest`
- `ValidationResponse`
- `ErrorResponse`

> همچنین مدل‌های `SourceRead`, `StatsRead`, `FrontierEntry` برای خروجی endpointها استفاده می‌شوند و نقش کلیدی در تایپ قرارداد پاسخ دارند.

## 3) Contract Sync Status

- **Last sync datetime (UTC):** `2026-04-27 10:29:44 UTC`
- **OpenAPI reference (runtime endpoint):** `/contracts/api/v1/openapi.json`
- **OpenAPI reference (repository file):** `contracts/api/v1/openapi.json`
- **Contract version:** `v1`
- **Sync command:** `PYTHONPATH=services/jooya_radar DATABASE_URL=sqlite:///./tmp-openapi.db python services/jooya_radar/scripts/export_openapi_contract.py`

## 4) وضعیت error handlerها

### وضعیت کلی: **فعال و یکپارچه**

- قرارداد خطاهای مستند OpenAPI در `radar/api/error_contracts.py` تعریف شده است:
  - `ERROR_RESPONSES`: کدهای `400` و `500`
  - `NOT_FOUND_ERROR_RESPONSE`: کد `404`
  - `with_not_found()`: ترکیب `400/404/500`
- helper با نام `build_error_detail(...)` برای ساخت payload قابل پیش‌بینی در `HTTPException.detail` استفاده می‌شود.
- در `radar/main.py` سه exception handler سراسری فعال است:
  - `HTTPException` → نرمال‌سازی payload به قرارداد `ErrorResponse`
  - `ValueError` → نگاشت مستقیم به `400` با `error_code=bad_request`
  - `Exception` عمومی → نگاشت به `500` با `error_code=internal_server_error`

### نتیجه

قرارداد خطا در سطح route و application هم‌راستا است: هم در مستندات OpenAPI و هم در runtime خروجی خطا شکل ثابتی دارد (`error_code`, `message`, `detail`, `trace_id`).

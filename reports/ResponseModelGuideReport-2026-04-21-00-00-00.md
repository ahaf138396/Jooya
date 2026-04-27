# راهنمای مدل‌های پاسخ (Response Model Guide)

این راهنما قرارداد پاسخ‌های موفق و خطا را برای endpointهای سرویس `jooya_radar` تعریف می‌کند.

## Canonical API Prefix & OpenAPI Contract

- **Canonical API prefix (versioned):** `/api/radar/v1`
- **Versioned OpenAPI endpoint (runtime):** `/contracts/api/v1/openapi.json`
- **Versioned OpenAPI file (repository):** [`contracts/api/v1/openapi.json`](../../../contracts/api/v1/openapi.json)
- **Export script:** `PYTHONPATH=services/jooya_radar DATABASE_URL=sqlite:///./tmp-openapi.db python services/jooya_radar/scripts/export_openapi_contract.py`

## 1) قرارداد موفق (`2xx`) برای هر گروه endpoint

### قرارداد یکپارچه Pagination (الزامی برای همه list endpointها)

همه endpointهایی که خروجی لیستی دارند **باید** از الگوی زیر پیروی کنند:

```json
{
  "items": [],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total": 0,
    "has_next": false
  }
}
```

- `items`: آرایه آیتم‌های صفحه جاری.
- `meta.page`: شماره صفحه (شروع از 1).
- `meta.page_size`: اندازه صفحه.
- `meta.total`: تعداد کل آیتم‌های منطبق.
- `meta.has_next`: اگر صفحه بعدی وجود داشته باشد `true`.

> قرارداد بالا برای تمام `...ListResponse`ها الزامی است و نباید از فیلدهای pagination پراکنده در ریشه پاسخ استفاده شود.

## Sources

- `POST /sources` → `SourceRead`
- `GET /sources` → `SourceListResponse`
- `GET /sources/{source_id}` → `SourceRead`
- `PATCH /sources/{source_id}` → `SourceRead`
- `POST /sources/{source_id}/enable` → `SourceRead`
- `POST /sources/{source_id}/disable` → `SourceRead`
- `POST /sources/{source_id}/reschedule-seeds` → `OperationResponse`
- `GET /sources/{source_id}/stats` → `StatsRead`

## Discovery

- `POST /discovery/{source_id}/sitemap/refresh` → `OperationResponse`
- `POST /discovery/{source_id}/seed/refresh` → `OperationResponse`
- `POST /discovery/validate-url` → `ValidationResponse`

## Scheduler

- `POST /scheduler/run-once` → `SchedulerRunResponse`
- `POST /scheduler/source/{source_id}/force-recrawl` → `OperationResponse`


### نمونه پاسخ operationها (`OperationResponse`)

- `reschedule-seeds`
```json
{
  "count": 3,
  "source_id": 12,
  "operation": "reschedule_seeds",
  "status": "ok"
}
```

- `seed/refresh`
```json
{
  "count": 3,
  "source_id": 12,
  "operation": "refresh_seed",
  "status": "ok"
}
```

- `sitemap/refresh`
```json
{
  "count": 42,
  "source_id": 12,
  "operation": "refresh_sitemap",
  "status": "ok"
}
```

- `force-recrawl`
```json
{
  "count": 2,
  "source_id": 12,
  "operation": "force_recrawl",
  "status": "ok"
}
```

## Stats

- `GET /stats/sources` → `list[StatsRead]`

## Health

- `GET /healthz` → `HealthResponse`
- `GET /readyz` → `ReadyResponse`

## Debug

- `GET /debug/frontier/sample` → `list[FrontierEntry]`

## Root

- `GET /` → `RootResponse`

---

## 2) قرارداد خطا (`400`, `404`, `500`) با نمونه JSON

بدنه خطاها باید با `ErrorResponse` هم‌خوان باشد:

```json
{
  "error_code": "string",
  "message": "string",
  "detail": "any | null",
  "trace_id": "string | null"
}
```

نمونه‌ها:

### 400 Bad Request

```json
{
  "error_code": "SOURCE_CREATE_INVALID",
  "message": "Invalid source payload.",
  "detail": "seed_url is invalid"
}
```

### 404 Not Found

```json
{
  "error_code": "SOURCE_NOT_FOUND",
  "message": "Source not found.",
  "detail": {
    "source_id": 42
  }
}
```

### 500 Internal Server Error

```json
{
  "error_code": "internal_server_error",
  "message": "An unexpected error occurred."
}
```

> نکته: `trace_id` اختیاری است و فقط زمانی برگردانده می‌شود که مقداردهی شده باشد.

---

## 3) Field Rules

قوانین زیر برای تمام schemaها در `radar/api/schemas.py` الزامی است:

- **Nullable فقط با `Optional[...]`:**
  - nullable بودن هیچ فیلدی با `| None` بدون `Optional` یا با مقدارهای مبهم نشان داده نشود.
  - برای هر فیلد اختیاری (`Optional`) توضیح کوتاه در `Field(description=...)` ثبت شود.
- **قیدهای صریح (`Field`) برای انواع مهم:**
  - همه شناسه‌ها (`id`, `source_id`, ...) باید `Field(..., gt=0)` داشته باشند.
  - شمارنده‌ها و pagination باید قیدهای صریح مانند `ge=0` / `gt=0` داشته باشند.
- **URLها باید تایپ‌شده باشند:**
  - از `HttpUrl` (یا در موارد خاص `AnyUrl`) استفاده شود؛ `str` خام برای URL ممنوع است.
- **datetime باید timezone-aware و UTC باشد:**
  - از `AwareDatetime` استفاده شود.
  - با validator تضمین شود offset برابر `+00:00` باشد.
- **Enum فقط از enumهای domain:**
  - فیلدهای enumی فقط باید از enumهای تعریف‌شده استفاده کنند (مثل `SourceKind`, `FrontierStatus`, `ErrorCategory`).
  - استفاده از `str` آزاد به‌جای enum برای این فیلدها مجاز نیست.

### JSON Examples (Valid / Invalid)

#### SourceRead

✅ معتبر:

```json
{
  "id": 12,
  "name": "Tech News",
  "kind": "web",
  "seed_url": "https://example.com",
  "sitemap_url": "https://example.com/sitemap.xml",
  "language": "fa",
  "category": "news",
  "priority": 10,
  "crawl_policy": {
    "max_depth": 3
  },
  "is_active": true,
  "created_at": "2026-04-21T09:30:00+00:00",
  "updated_at": "2026-04-21T10:00:00+00:00"
}
```

❌ نامعتبر (ID غیرمجاز + datetime غیر UTC + URL نامعتبر):

```json
{
  "id": 0,
  "name": "Tech News",
  "kind": "web",
  "seed_url": "not-a-url",
  "is_active": true,
  "created_at": "2026-04-21T09:30:00",
  "updated_at": "2026-04-21T10:00:00+03:30"
}
```

#### FrontierEntry

✅ معتبر:

```json
{
  "id": 2001,
  "url": "https://example.com/a",
  "source_id": 12,
  "depth": 1,
  "priority": 5,
  "status": "pending",
  "error_category": null
}
```

❌ نامعتبر (enum خارج از مقدارهای مجاز + source_id غیرمجاز):

```json
{
  "id": 2001,
  "url": "https://example.com/a",
  "source_id": -1,
  "depth": 1,
  "priority": 5,
  "status": "queued-later",
  "error_category": "unknown"
}
```

#### ValidationResponse

✅ معتبر:

```json
{
  "host": "example.com",
  "source_id": null,
  "robots_allowed": true,
  "normalized_url": "https://example.com/path"
}
```

❌ نامعتبر (`source_id` nullable نیست اگر مقدار دارد، باید > 0 باشد + URL نامعتبر):

```json
{
  "host": "example.com",
  "source_id": 0,
  "robots_allowed": true,
  "normalized_url": "example.com/path"
}
```

---

## 4) قواعد نام‌گذاری مدل‌ها

- برای DTOهای ورودی/خروجی موجودیت اصلی از الگوی زیر استفاده کنید:
  - `EntityCreate` برای ورودی ایجاد
  - `EntityUpdate` برای ورودی ویرایش
  - `EntityRead` برای خروجی تک رکورد
- برای خروجی‌های تجمیعی/لیستی:
  - `EntityListResponse` (شامل `items` + pagination/meta)
- برای endpointهای عملیاتی:
  - `OperationNameResponse` (مثل `SchedulerRunResponse`)
- برای خطا:
  - همیشه از `ErrorResponse` استفاده شود.
- suffix پیشنهادی:
  - Request body: `...Request`
  - Response body: `...Response`

---

## 5) نحوه افزودن endpoint جدید

1. **تعریف مدل‌ها** در `radar/api/schemas.py`
   - مدل ورودی و خروجی endpoint را اضافه کنید.
2. **تعریف route** در فایل مناسب در `radar/api/routes/`
   - `response_model=...` را صریح تنظیم کنید.
   - `responses=ERROR_RESPONSES` یا `responses=with_not_found()` را اضافه کنید.
3. **مدیریت خطاها**
   - برای خطاهای domain/validation از `HTTPException` با `build_error_detail(...)` استفاده کنید.
4. **تست قرارداد**
   - تست endpoint اضافه کنید و shape پاسخ موفق/خطا را assert کنید.
5. **مستندسازی**
   - این فایل راهنما و گزارش فعالیت را در صورت نیاز به‌روزرسانی کنید.

---

## 6) چک‌لیست سریع پیش از merge

- [ ] endpoint دارای `response_model` است.
- [ ] کدهای خطای endpoint مستند هستند (`400/404/500` در صورت نیاز).
- [ ] payload خطا با `ErrorResponse` سازگار است.
- [ ] نمونه JSON در تست‌ها قابل اعتبارسنجی است.

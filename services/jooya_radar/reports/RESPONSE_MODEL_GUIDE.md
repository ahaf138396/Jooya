# راهنمای مدل‌های پاسخ (Response Model Guide)

این راهنما قرارداد پاسخ‌های موفق و خطا را برای endpointهای سرویس `jooya_radar` تعریف می‌کند.

## 1) قرارداد موفق (`2xx`) برای هر گروه endpoint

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

## 3) قواعد نام‌گذاری مدل‌ها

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

## 4) نحوه افزودن endpoint جدید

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

## 5) چک‌لیست سریع پیش از merge

- [ ] endpoint دارای `response_model` است.
- [ ] کدهای خطای endpoint مستند هستند (`400/404/500` در صورت نیاز).
- [ ] payload خطا با `ErrorResponse` سازگار است.
- [ ] نمونه JSON در تست‌ها قابل اعتبارسنجی است.

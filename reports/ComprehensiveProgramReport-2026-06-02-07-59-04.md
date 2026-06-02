# ComprehensiveProgramReport - 2026-06-02 07:59:04 UTC

## 1) دامنه، روش بررسی و دقت‌سنجی

این گزارش بر اساس مطالعه‌ی تمام فایل‌های Markdown موجود در پوشه‌ی ریشه‌ی `reports/` تهیه شده است. در زمان بررسی، این پوشه شامل **51 گزارش** بود که بازه‌ی زمانی آن‌ها از **2026-04-21** تا **2026-06-02** را پوشش می‌دهد. علاوه بر مطالعه‌ی گزارش‌ها، برای کنترل تصویر معماری فعلی، چند فایل کلیدی پروژه نیز به‌صورت مستقیم بررسی شد؛ از جمله `core/docker-compose.yml`، `contracts/api/v1/openapi.json`، `services/jooya_radar/radar/main.py`، `services/jooya_radar/radar/api/routes/auth.py`، `services/jooya_radar/radar/domain/services/auth_service.py` و `services/jooya_radar_ui/src/api/auth.ts`.

دستورهای اصلی استفاده‌شده برای ممیزی:

```bash
find reports -maxdepth 1 -type f -name '*.md' -printf '%f\n' | sort
find reports -maxdepth 1 -type f -name '*.md' | wc -l
python - <<'PY'
from pathlib import Path
for p in sorted(Path('reports').glob('*.md')):
    txt = p.read_text(encoding='utf-8', errors='replace')
    print(p.name, len(txt.splitlines()), len(txt.split()))
PY
sed -n '1,220p' core/docker-compose.yml
python - <<'PY'
import json
j = json.load(open('contracts/api/v1/openapi.json'))
print(len(j.get('paths', {})))
for k in sorted(j.get('paths', {})):
    print(k)
PY
```

> نکته‌ی دامنه: چند گزارش قدیمی/کمکی در مسیر `services/jooya_radar/reports/` نیز وجود دارد، اما درخواست کاربر صریحاً روی «پوشه `reports`» متمرکز بود؛ بنابراین مبنای این گزارش، 51 فایل موجود در `reports/` ریشه‌ی مخزن است. با این حال، وجود گزارش‌های بیرون از `reports/` در بخش ریسک‌های ساختاری ذکر شده است.

---

## 2) جمع‌بندی مدیریتی بسیار فشرده

Jooya یک سامانه‌ی چندبخشی برای **کشف، خزش، ذخیره‌سازی، پایش، مدیریت منابع، صف frontier، تحلیل کیفیت محتوا و آماده‌سازی داده برای جست‌وجو/نمایه‌سازی** است. تصویر کلی سیستم از گزارش‌ها و فایل‌های فعلی چنین است:

1. **JooyaCrawler** مسئول crawl واقعی، parsing، تشخیص feed/sitemap، رعایت robots، تصمیم‌گیری کیفیت، deduplication، ذخیره‌ی محتوای خام/متادیتا و ارسال/مصرف frontier است.
2. **Jooya Radar API** یک سرویس FastAPI است که contract رسمی، endpointهای source/discovery/scheduler/stats/health/debug/auth، کنترل خطای یکنواخت، trace/correlation id، rate limiting، auth مبتنی بر JWT، و لایه‌ی repository/unit-of-work را فراهم می‌کند.
3. **Jooya Radar UI** یک پنل React/Vite/TypeScript است که وضعیت سامانه، منابع، frontier، health، scheduler، discovery و auth/login/logout/refresh را نمایش و مدیریت می‌کند.
4. **Storage/Data Layer** شامل PostgreSQL برای داده‌ی عملیاتی/مدل‌های Radar و بخشی از Crawler، MongoDB برای محتوای خام/متنی، OpenSearch برای نمایه‌سازی جست‌وجویی، و migration/indexing/retention برای کنترل رشد داده است.
5. **Observability/Operations** شامل Prometheus، Loki، Promtail، Grafana، dashboardهای crawler/content، لاگ ساختاریافته، trace/correlation id، health/ready endpoints و ثبت خطاهای API است.

وضعیت بلوغ کلی بر اساس گزارش‌ها: **سیستم از مرحله‌ی تحلیل اولیه و رفع ناسازگاری‌های schema/type عبور کرده و اکنون وارد فاز سخت‌سازی عملیاتی، امنیت auth، پایداری startup، تفکیک metadata، index optimization و تولیدی‌سازی indexer شده است.** با این حال، چند ریسک باز مهم باقی است: **rate limiting در حافظه، شکست‌های بخشی در تست کامل Crawler، پراکندگی برخی گزارش‌ها بیرون از root reports، نیاز به baseline واقعی پایگاه‌داده برای بعضی indexها، و ضرورت hardening عملیاتی برای multi-replica/production.**

---

## 3) نقشه‌ی معماری کل سیستم

### 3.1 لایه‌های اصلی

| لایه | مسئولیت | اجزای شاخص | وضعیت از دید گزارش‌ها |
|---|---|---|---|
| Crawler | کشف و خزش وب، parsing، کیفیت، dedup، ذخیره | `services/JooyaCrawler/crawler/*` | بالغ ولی دارای چند تست legacy/ناهماهنگ در اجرای کامل |
| Radar API | API مدیریتی/عملیاتی، contract، auth، scheduler، source، stats | `services/jooya_radar/radar/*` | در فاز نسبتاً پایدار؛ آخرین اجرای کامل تست Radar موفق بوده است |
| Radar UI | پنل مدیریتی و observability کاربر | `services/jooya_radar_ui/src/*` | همگام با contract، دارای auth layer و بهبودهای UX |
| PostgreSQL | داده‌ی عملیاتی، queues/frontier، auth، metadata core | container `postgres` و migrationهای Alembic | schema بهبود یافته؛ indexهای frontier/core metadata اصلاح شده‌اند |
| MongoDB | raw/text/content storage برای crawler | container `mongo` | index/retention/partial index audit انجام شده است |
| OpenSearch | نمایه‌سازی جست‌وجویی | `services/opensearch_indexer.py` و container `opensearch` | indexer تولیدی‌تر شده؛ bulk/idempotency/retry/DLQ/metrics دارد |
| Observability | metrics/logs/dashboard/health | Prometheus, Loki, Promtail, Grafana | dashboard و health UX ارتقا یافته؛ trace/correlation کامل‌تر شده است |

### 3.2 سرویس‌های runtime در Docker Compose

فایل compose فعلی سرویس‌های زیر را نشان می‌دهد:

- `postgres` روی پورت local `5433` برای پایگاه‌داده اصلی.
- `mongo` روی پورت local `27018` برای ذخیره‌ی crawler.
- `radar` با FastAPI/Uvicorn روی پورت local `8000`.
- `radar_panel` روی پورت local `8002`.
- `crawler` روی شبکه‌ی backend.
- `prometheus`، `loki`، `promtail` و `grafana` برای observability.
- `opensearch` روی پورت‌های local `9200` و `9600` با حالت single-node.

این چیدمان نشان می‌دهد سامانه از ابتدا برای جداسازی concernها و شبکه‌ها طراحی شده است: `backend_net` برای داده/سرویس‌های backend، `radar_net` برای API/UI، `monitoring` برای پایش و `search_net` برای OpenSearch.

---

## 4) API و قرارداد رسمی Radar

### 4.1 دامنه endpointها

قرارداد OpenAPI فعلی در `contracts/api/v1/openapi.json` شامل **21 path** است:

- `/`
- `/api/radar/v1/healthz`
- `/api/radar/v1/readyz`
- `/api/radar/v1/auth/login`
- `/api/radar/v1/auth/refresh`
- `/api/radar/v1/auth/logout`
- `/api/radar/v1/auth/me`
- `/api/radar/v1/auth/change-password`
- `/api/radar/v1/sources`
- `/api/radar/v1/sources/{source_id}`
- `/api/radar/v1/sources/{source_id}/enable`
- `/api/radar/v1/sources/{source_id}/disable`
- `/api/radar/v1/sources/{source_id}/stats`
- `/api/radar/v1/sources/{source_id}/reschedule-seeds`
- `/api/radar/v1/discovery/validate-url`
- `/api/radar/v1/discovery/{source_id}/seed/refresh`
- `/api/radar/v1/discovery/{source_id}/sitemap/refresh`
- `/api/radar/v1/scheduler/run-once`
- `/api/radar/v1/scheduler/source/{source_id}/force-recrawl`
- `/api/radar/v1/stats/sources`
- `/api/radar/v1/debug/frontier/sample`

### 4.2 بلوغ contract و type-safety

گزارش‌های `RadarUiTypeSyncReport`، `RadarTypeRefactorReport`، `ClientSchemaMigrationReport`، `EnumSyncReport` و `radar_error_response_report` نشان می‌دهند که بخش مهمی از کارهای قبلی روی هم‌ترازی بین backend schema، OpenAPI، client TypeScript و enumها انجام شده است. نتیجه‌ی این خط کاری:

- مدل‌های پاسخ API به قراردادهای typed نزدیک‌تر شده‌اند.
- enumهای Radar/Crawler/UI همگام‌تر شده‌اند.
- `ErrorResponse` در schema، runtime و OpenAPI تثبیت شده است.
- route decoratorها برای پاسخ‌های خطا بررسی شده‌اند.
- client UI از contract تولیدشده استفاده می‌کند و checkهای contract نیز اضافه شده‌اند.

### 4.3 خطا، trace و correlation

گزارش‌های `trace_id_middleware_report`، `radar_error_response_report` و `CorrelationIdPropagationReport` نشان می‌دهند که سیستم خطا و ردیابی درخواست‌ها به شکل قابل اتکاتری درآمده است:

- trace id در ابتدای request تولید/اعتبارسنجی می‌شود.
- `X-Trace-Id` معتبر reuse می‌شود و مقدار نامعتبر با UUID جدید جایگزین می‌شود.
- `trace_id` وارد `request.state`، error response و structured log می‌شود.
- HTTPException، RequestValidationError، ValueError و Exception عمومی به contract واحد نزدیک شده‌اند.
- correlation id در مسیرهای crawler/frontier/domain context propagation تقویت شده است.

### 4.4 ثبت و نگهداری خطاهای API

گزارش `api_error_events_retention_policy.md` نشان می‌دهد که برای خطاهای API سیاست retention تعریف شده است. کد فعلی `main.py` نیز نشان می‌دهد خطاهای status 4xx/5xx با `trace_id`، path، method، status، error_code و پیام sanitize شده ثبت می‌شوند و purge بر اساس retention انجام می‌شود. نکته‌ی مثبت: sanitize برای email/token/secret و کلیدهای حساس در نظر گرفته شده است. نکته‌ی نیازمند دقت: ثبت خطا در مسیر request می‌تواند در بار بسیار بالا هزینه‌ی DB ایجاد کند و برای تولید بزرگ باید capacity آن پایش شود.

---

## 5) احراز هویت و امنیت

### 5.1 وضعیت نهایی auth بر اساس آخرین گزارش

آخرین گزارش پوشه، `JwtAuthRotationReport-2026-06-02-07-36-27.md`، مهم‌ترین تغییر امنیتی اخیر را توضیح می‌دهد: مهاجرت از توکن ثابت/بررسی سطحی middleware به **JWT dependency-based authentication** در FastAPI.

قابلیت‌های فعلی:

- تنظیمات JWT شامل secret، algorithm، TTLهای access/refresh، issuer، audience، rotation flags و revoke-on-reuse.
- صدور access token و refresh token.
- hash امن refresh token با HMAC-SHA256 و عدم ذخیره‌ی plaintext refresh token.
- اعتبارسنجی signature، header، `exp`، `nbf`، `iss`، `aud`، `token_type` و claimهای اجباری.
- refresh token rotation: هر refresh موفق، token قبلی را revoke و token جدید صادر می‌کند.
- reuse/mismatch detection و در صورت فعال بودن policy، revoke همه‌ی refresh tokenهای کاربر.
- حذف `RADAR_ADMIN_TOKEN` و حذف middleware قدیمی bearer-only.
- حفاظت routeهای خصوصی با `require_authenticated_user` و کنترل role با `require_role("admin")`.

### 5.2 endpointهای auth

بر اساس گزارش‌ها و کد فعلی، auth این endpointها را پوشش می‌دهد:

- `POST /auth/login`: بررسی username/password، audit log، auto rehash رمزهای legacy، صدور token pair.
- `POST /auth/refresh`: اعتبارسنجی refresh، revoke قبلی، صدور جفت token جدید.
- `POST /auth/logout`: revoke refresh token فعال.
- `GET /auth/me`: دریافت اطلاعات کاربر فعلی.
- `PATCH /auth/me`: به‌روزرسانی username با کنترل uniqueness.
- `POST /auth/change-password`: بررسی رمز فعلی، قواعد پیچیدگی رمز جدید، جلوگیری از رمز تکراری، revoke tokenهای فعال.

### 5.3 hardening رمز عبور

گزارش `AuthPasswordHardeningReport` نشان می‌دهد hash رمز از SHA-256 بدون salt به PBKDF2-HMAC-SHA256 با salt تصادفی و iteration بالا منتقل شده است. فرمت ذخیره‌ی hash الگوریتم‌دار است و legacy hashها در login موفق auto-rehash می‌شوند. این یک بهبود امنیتی جدی است، چون امکان مهاجرت تدریجی کاربران قدیمی را بدون reset اجباری فراهم می‌کند.

### 5.4 UI auth و caveat امنیتی

گزارش `AuthUiLayerReport` و کد `src/api/auth.ts` نشان می‌دهد UI:

- access token را در memory نگه می‌دارد.
- refresh token را در `localStorage` با کلید `jooya.refresh_token` ذخیره می‌کند.
- روی 401 تلاش refresh دارد و در صورت شکست auth state را پاک می‌کند.
- logout، refresh و login را در ماژول جداگانه پیاده کرده است.

ریسک: ذخیره‌ی refresh token در localStorage در برابر XSS حساس است. در گزارش هم caveat امنیتی ذکر شده و برای تولید سخت‌گیرانه بهتر است مسیر cookie امن HttpOnly/SameSite یا BFF/secure session بررسی شود.

### 5.5 نتیجه تست‌های auth

آخرین گزارش JWT اعلام کرده است:

- اجرای هدفمند auth/config/scheduler: `16 passed, 1 warning`.
- اجرای کامل تست‌های Radar: `71 passed, 1 warning`.

این قوی‌ترین شواهد تستی موجود در گزارش‌ها برای سلامت فعلی Radar است.

---

## 6) Jooya Radar API - بررسی جداگانه هر بخش

### 6.1 Health و readiness

گزارش‌های `HealthStatusHelperReport` و `HealthPageUXReport` نشان می‌دهند health از سطح endpoint خام به یک UX بهتر در UI و helper مشترک برای status mapping ارتقا یافته است. API دارای `healthz` و `readyz` است. گزارش `DegradedStartupReport` نیز نشان می‌دهد startup سرویس به حالت degraded مقاوم‌تر شده تا نبود DB یا مشکل transient الزاماً باعث از کار افتادن کامل app نشود.

### 6.2 Sources

گزارش‌های `SourcesPageEditConstraintsReport`، `SourcesSortingReport`، `SourceDetailNavigationReport` و بخشی از `FullReport` نشان می‌دهند sourceها یکی از محورهای اصلی سامانه‌اند. قابلیت‌ها:

- لیست منابع.
- فعال/غیرفعال‌سازی source.
- مشاهده‌ی آمار source.
- navigation به detail.
- constraints برای edit.
- sorting قابل پیش‌بینی در UI.

نکته‌ی بلوغ: source management هم در API و هم در UI چند مرحله اصلاح شده و اکنون به قرارداد typed نزدیک‌تر است.

### 6.3 Discovery

مسیرهای discovery شامل validate URL، refresh seed و refresh sitemap هستند. گزارش‌های `SchedulerRoutesUoWReport`، `CrawlSchemaFixReport` و `QueueSoTReport` نشان می‌دهند عملیات discovery/frontier به سمت contract مرکزی‌تر و unit-of-work امن‌تر حرکت کرده است.

### 6.4 Scheduler

گزارش `SchedulerRoutesUoWReport` بیان می‌کند routeهای `refresh_seeds` و `reschedule_seeds` به UoW منتقل شده‌اند و تست dependencyها گسترش یافته است. گزارش `JwtAuthRotationReport` نیز نشان می‌دهد تست‌های scheduler با auth جدید هماهنگ شده‌اند. endpointهای فعلی شامل `scheduler/run-once` و `scheduler/source/{source_id}/force-recrawl` هستند.

### 6.5 Stats

Stats API برای آمار sourceها و وضعیت کلی استفاده می‌شود. گزارش‌های UI/observability نشان می‌دهند این داده‌ها در Overview/Stats/Health منعکس می‌شوند. از دید معماری، stats باید read-heavy باشد و indexهای مناسب frontier/source در گزارش‌های index optimization به این نیاز کمک می‌کنند.

### 6.6 Debug

مسیر `debug/frontier/sample` در OpenAPI وجود دارد. این مسیر باید در production با دقت role/permission محدود شود، چون نمونه‌برداری frontier می‌تواند اطلاعات عملیاتی حساس را افشا کند. گزارش JWT نشان می‌دهد routeهای protected زیر dependency auth قرار گرفته‌اند.

### 6.7 Rate limiting و backpressure

گزارش‌های `RateLimitMiddlewareReport` و `BackpressureControllerReport` نشان می‌دهند کنترل بار در سطح API/worker اضافه شده است. کد فعلی rate limiter در `main.py` in-memory است و خود کد TODO تولیدی برای جایگزینی با backend مشترک مثل Redis دارد. بنابراین وضعیت فعلی برای تک‌فرایند/توسعه مناسب‌تر از multi-replica production است.

---

## 7) JooyaCrawler - بررسی جداگانه

### 7.1 نقش کلی Crawler

گزارش `JooyaCrawler-report.md` و `FullReport-2026-04-21.md` تصویر Crawler را به‌عنوان موتور اصلی خزش نشان می‌دهند. مسئولیت‌ها:

- خواندن تنظیمات و env.
- مدیریت workerها و depth/workers.
- احترام به robots و سیاست دامنه.
- parsing HTML/XML/feed/sitemap.
- استخراج متن/کیفیت/سیگنال‌ها.
- تصمیم‌گیری crawl/indexability.
- ذخیره در PostgreSQL و MongoDB.
- مدیریت queue/frontier.
- تولید metrics و گزارش‌های کیفیت.

### 7.2 Parsing و quality

Crawler دارای ماژول‌هایی برای HTML extraction، feed detection، XML sitemap parsing، language/quality/spam signals، sentence/block ranking و near dedup است. گزارش‌های language confidence و spam columns نشان می‌دهند مدل metadata برای کیفیت و spam تکامل یافته است:

- `PostgresLanguageConfidenceFixReport`: اصلاح ستون/رفتار language confidence.
- `PostgresSpamColumnsReport`: افزودن/اصلاح ستون‌های spam.
- `PageMetadataSplitReport`: جداسازی metadata core از analytics.

### 7.3 Dedup و metadata split

گزارش `PageMetadataSplitReport-2026-05-30-05-45-30.md` یکی از مهم‌ترین تغییرات داده‌ای Crawler است. قبلاً فیلدهای سنگین و سبک metadata در یک جدول/row بازنویسی می‌شدند. اکنون:

- جدول core `page_metadata` برای identity، routing/indexability و dedup-critical باقی مانده است.
- جدول `page_metadata_analytics` برای طول‌ها، شمارنده‌ها، کیفیت، زبان، spam، ratios و payloadهای تحلیلی ساخته شده است.
- هدف: کاهش هزینه‌ی write و کوچک‌تر شدن hot pathهای duplicate detection.
- migration دارای backfill و compatibility window است و ستون‌های legacy برای rollback/readers قدیمی حذف نشده‌اند.

### 7.4 Queue و frontier

گزارش‌های `QueueSoTReport`، `FrontierBulkUpsertReport`، `FrontierIndexOptimizationReport` و `CrawlSchemaFixReport` نشان می‌دهند frontier/queue یکی از پرتکرارترین و حساس‌ترین مسیرهای سیستم است. کارهای انجام‌شده:

- single source of truth برای queue/frontier.
- bulk upsert برای کاهش overhead.
- indexهای frontier مطابق query path.
- UoW در مسیرهای scheduler/discovery.
- اصلاح schema و compatibility برای crawl schema.

ریسک باقی‌مانده: گزارش index optimization می‌گوید baseline واقعی `EXPLAIN ANALYZE` در محیط فعلی محدود بوده و برای محیط واقعی باید قبل/بعد latency و row scan ثبت شود.

### 7.5 Worker management

گزارش‌های `WorkerSupervisorReport` و `LatencyAdaptiveWorkerManagerReport` نشان می‌دهند سامانه به سمت کنترل هوشمند worker رفته است:

- supervisor برای workerها.
- سازگاری تعداد/رفتار worker با latency.
- backpressure برای جلوگیری از فشار بیش از حد.

این بخش برای production حیاتی است، چون crawler به‌راحتی می‌تواند باعث فشار DB، network یا target domains شود.

### 7.6 وضعیت تست Crawler

گزارش `PageMetadataSplitReport` اعلام کرده است:

- تست‌های هدفمند `test_postgres_init.py` و `test_worker_recrawl.py`: `11 passed`.
- اجرای کامل `services/JooyaCrawler/tests`: `136 passed, 7 failed`.

شکست‌های ذکرشده عمدتاً legacy/contract mismatch توصیف شده‌اند: decision engine نسخه/threshold، انتظار newline در extractor، تست robots با interface نامنطبق، و dummy ناقص در XML processing. با این حال، تا زمانی که این تست‌ها اصلاح/triage نشوند، سلامت کامل Crawler را نباید 100٪ بسته‌شده تلقی کرد.

---

## 8) Radar UI - بررسی جداگانه

### 8.1 فناوری و ساختار

UI بر پایه‌ی Vite/React/TypeScript است و صفحات اصلی آن شامل Overview، Sources، Source Detail، Discovery، Scheduler، Frontier، Health، Stats و URL Inspector است. گزارش‌های `RadarUiTypeSyncReport` و `ClientSchemaMigrationReport` نشان می‌دهند UI به OpenAPI و typeهای تولیدشده نزدیک شده است.

### 8.2 Auth UI

گزارش‌های `AuthUiLayerReport` و `UiLoginI18nUpgradeReport` نشان می‌دهند UI اکنون:

- login/logout/refresh دارد.
- Authorization header را برای APIهای private تزریق می‌کند.
- public/private API behavior را جدا کرده است.
- i18n/متن‌های login را بهبود داده است.
- loading/error/auth states را قابل پیش‌بینی‌تر کرده است.

### 8.3 صفحات و UXهای اصلاح‌شده

گزارش‌ها به این اصلاحات اشاره دارند:

- `HealthPageUXReport`: UX بهتر برای health، status و diagnostics.
- `SourceDetailNavigationReport`: navigation detail source.
- `SourcesSortingReport`: sorting پایدار/قابل تست.
- `SourcesPageEditConstraintsReport`: محدودیت‌های edit و validation در صفحه source.
- `ObservabilityDashboardReport`: dashboard observability.

### 8.4 CORS و deployment UI

گزارش‌های `CorsFixReport` و `CorsFrontendDiagnosticsReport` نشان می‌دهند مسئله‌ی CORS عمدتاً از رفتار base URL frontend و wiring deployment ناشی شده بود. اصلاحات انجام شده‌اند، اما توصیه‌ی عملیاتی باقی است: در production باید base URL، reverse proxy و allowed origins با هم دقیقاً هم‌راستا شوند تا browser مسیر proxy را دور نزند.

---

## 9) Storage، دیتابیس‌ها و migrationها

### 9.1 PostgreSQL

گزارش `StorageReport` PostgreSQL را محل اصلی داده‌های عملیاتی Radar و بخشی از Crawler معرفی می‌کند. گزارش‌های بعدی نشان می‌دهند schema به شکل تدریجی harden شده است:

- auth users/refresh/audit models و migrationها.
- enum fix برای جلوگیری از DuplicateObject در PostgreSQL.
- bootstrap Alembic برای Radar.
- ستون‌های language confidence و spam.
- split metadata core/analytics.
- frontier index optimization.
- API error events retention.

### 9.2 MongoDB

گزارش‌های `MongoIndexAuditReport` و `MongoPartialIndexCompatibilityReport` نشان می‌دهند Mongo برای داده‌ی raw/content crawler استفاده می‌شود و indexها/partial indexها از نظر compatibility بررسی شده‌اند. گزارش `DataRetentionPolicyReport` نیز retention برای Mongo را مشخص می‌کند، از جمله lifecycle fingerprintهای domain block.

### 9.3 OpenSearch

گزارش `OpenSearchIndexerReport-2026-05-30-06-06-52.md` بیان می‌کند indexer به سمت production readiness حرکت کرده است:

- entrypoint قابل اجرا.
- env-based config.
- قرارداد مصرف صف.
- bulk upsert و idempotency.
- retry با exponential backoff.
- dead-letter path.
- structured logging.
- metrics Prometheus.

این بخش برای search/indexing downstream مهم است، اما نیازمند smoke/runtime check در محیط دارای OpenSearch واقعی است.

### 9.4 Retention و governance داده

گزارش‌های `DataRetentionPolicyReport` و `api_error_events_retention_policy.md` نشان می‌دهند پروژه برای رشد داده سیاست‌گذاری کرده است. نقاط مثبت:

- retention برای crawler/radar.
- purge خطاهای API.
- پیشنهاد partition strategy برای phase 2.
- SLA نگهداری dataset.

ریسک: retention policy زمانی ارزشمند است که jobهای purge/maintenance در production واقعاً زمان‌بندی و monitor شوند.

---

## 10) Observability، عملیات و پایداری

### 10.1 Stack پایش

`core/docker-compose.yml` نشان می‌دهد Prometheus، Loki، Promtail و Grafana به‌صورت سرویس‌های جداگانه تعریف شده‌اند. گزارش‌های `ObservabilityDashboardReport` و `HealthPageUXReport` نشان می‌دهند علاوه بر زیرساخت، UI و dashboardهای قابل استفاده نیز توسعه یافته‌اند.

### 10.2 Logging و traceability

trace id، correlation id، structured logs و ثبت api error event، مسیر عیب‌یابی request-to-error را بهتر کرده‌اند. این برای سیستم crawler/radar که مسیرهای async/worker و API دارد بسیار مهم است.

### 10.3 Degraded startup

گزارش `DegradedStartupReport` نشان می‌دهد startup در برابر failureهای dependency مقاوم‌تر شده است. این موضوع برای production مهم است، چون readiness باید بتواند dependencyهای مشکل‌دار را نشان دهد بدون اینکه کل process بی‌دلیل crash-loop شود.

### 10.4 Backpressure و adaptive latency

گزارش‌های backpressure و latency adaptive worker manager نشان می‌دهند سیستم تلاش کرده load را کنترل کند. این نقطه قوت معماری است، اما باید با metricهای runtime مثل queue depth، DB latency، error rate، crawl success rate و OpenSearch bulk failure rate validate شود.

---

## 11) خط زمانی فنی از روی گزارش‌ها

### 2026-04-21: فاز شناخت و تثبیت پایه

- گزارش جامع برنامه و storage تهیه شد.
- JooyaCrawler و Jooya Radar به‌صورت کلی تحلیل شدند.
- error contract و trace id middleware در Radar تثبیت شد.

### 2026-04-27: فاز هم‌ترازی schema/type و frontier

- type sync بین UI/Radar.
- refactor نوع‌ها و enumها.
- migration client schema.
- queue SoT.
- health helper.
- frontier bulk upsert.
- scheduler routes به UoW.
- audit پوشه گزارش‌ها و deep review.

### 2026-04-29: فاز رفع ناسازگاری DB/CORS

- CORS fix.
- language confidence fix.
- spam columns در PostgreSQL.

### 2026-05-05: فاز UX، source، rate limit و backpressure

- diagnostics مربوط به CORS frontend.
- navigation source detail.
- health UX.
- sorting sources.
- rate limit middleware.
- backpressure controller.
- latency adaptive worker manager.

### 2026-05-06: فاز DB/index/retention و worker reliability

- worker supervisor.
- data retention policy.
- Mongo index audit.
- frontier index optimization.
- reports master audit.
- crawl schema fix.
- Mongo partial index compatibility.
- correlation id propagation.
- Radar Alembic bootstrap.

### 2026-05-18: فاز auth و observability UI

- observability dashboard.
- auth whitelist redesign.
- auth UI layer.
- auth domain/infra.
- auth middleware tests.
- auth migration enum fix.
- login i18n.
- auth profile endpoints.
- password hardening.

### 2026-05-30: فاز تولیدی‌سازی داده/search/testing

- split page metadata.
- degraded startup.
- OpenSearch indexer.
- Radar testing layers.

### 2026-06-02: فاز JWT rotation و auth hardening نهایی‌تر

- JWT dependency-based auth.
- refresh token hashing/storage/rotation/reuse handling.
- حذف admin token ثابت.
- اجرای کامل تست Radar با نتیجه موفق.

---

## 12) وضعیت تست‌ها و شواهد اعتبارسنجی از گزارش‌ها

| حوزه | شواهد گزارش‌شده | نتیجه |
|---|---|---|
| Radar کامل | `PYTHONPATH=services/jooya_radar pytest -q services/jooya_radar/test` | `71 passed, 1 warning` |
| Auth/config/scheduler هدفمند | تست‌های auth middleware/config/scheduler dependencies | `16 passed, 1 warning` |
| Auth middleware قبلی | `pytest -q services/jooya_radar/test/test_admin_auth_middleware.py` | `5 passed` |
| Trace middleware | `pytest -q test/test_trace_id_middleware.py` | `3 passed` |
| Page metadata split هدفمند | `pytest -q services/JooyaCrawler/tests/test_postgres_init.py services/JooyaCrawler/tests/test_worker_recrawl.py` | `11 passed` |
| Crawler کامل | `pytest -q services/JooyaCrawler/tests` | `136 passed, 7 failed` |
| OpenAPI regeneration | script تولید `contracts/api/v1/openapi.json` و UI contract | موفق |
| Frontier baseline | نیازمند DB واقعی برای EXPLAIN/latency | محدودیت محیط/نیاز عملیاتی |

برداشت دقیق: Radar در آخرین وضعیت گزارش‌شده از نظر تست بسیار سالم‌تر از Crawler است. Crawler دارای حجم تست بالا و pass زیاد است، اما 7 failure باز در اجرای کامل دارد که باید triage شود.

---

## 13) ریسک‌ها، شکاف‌ها و بدهی‌های فنی باز

### 13.1 ریسک‌های high priority

1. **Rate limiting in-memory**: برای چند replica یا چند process قابل اتکا نیست؛ باید Redis یا backend مشترک جایگزین شود.
2. **تست‌های کامل Crawler هنوز green نیستند**: 7 failure گزارش‌شده باید یا اصلاح شوند یا به‌صورت رسمی legacy/expected دسته‌بندی شوند.
3. **ذخیره refresh token در localStorage در UI**: نسبت به XSS حساس است؛ برای production سخت‌گیرانه بهتر است HttpOnly secure cookie/BFF بررسی شود.
4. **baseline واقعی indexها کامل نیست**: برخی گزارش‌های index optimization به نبود محیط واقعی DB/EXPLAIN اشاره دارند.
5. **گزارش‌های خارج از root reports**: وجود `services/jooya_radar/reports/*` با دستور «کلیه گزارشات در پوشه reports» هم‌راستا نیست.

### 13.2 ریسک‌های medium priority

1. **CORS/deployment wiring**: باید در محیط نهایی با reverse proxy و allowed origins تست browser واقعی شود.
2. **OpenSearch indexer runtime**: design خوب است، اما نیاز به smoke test با OpenSearch و queue واقعی دارد.
3. **Retention job operationalization**: policy تعریف شده، اما باید اجرای زمان‌بندی‌شده و metricهای purge مشخص باشد.
4. **Debug endpoint exposure**: مسیرهای debug باید فقط برای نقش مجاز/محیط امن فعال بمانند.
5. **Compatibility window metadata split**: ستون‌های legacy عمداً باقی مانده‌اند؛ باید پایان پنجره سازگاری و cleanup migration آینده تعیین شود.

### 13.3 ریسک‌های process/reporting

1. چند فایل گزارش با الگوی نام‌گذاری جدید `{JobName}Report-{Date}-{Time}.md` منطبق نیستند، مانند `radar_error_response_report.md`، `trace_id_middleware_report.md`، `api_error_events_retention_policy.md`، `jooya_radar-report.md` و `JooyaCrawler-report.md`.
2. زبان و سطح جزئیات گزارش‌ها ناهمگن است؛ برخی گزارش‌ها بسیار کوتاه‌اند، مثل `AuthDomainInfraReport`.
3. برای گزارش‌های آینده بهتر است template ثابت شامل Scope، Files Changed، Validation، Risks، Rollback و Follow-up اعمال شود.

---

## 14) پیشنهادهای اجرایی دقیق

### 14.1 اقدامات فوری پیشنهادی

1. **Green کردن کامل تست‌های Crawler**:
   - decision engine version/threshold را با قرارداد فعلی هماهنگ کنید.
   - تست‌های extractor و robots را با interface فعلی اصلاح کنید.
   - dummyهای XML processing را کامل کنید.
2. **انتقال rate limiting به Redis**:
   - کلید بر اساس user/token/IP/path.
   - TTL window و atomic increment.
   - metric برای rate-limit hit.
3. **Runtime smoke برای OpenSearch indexer**:
   - اجرای local compose با OpenSearch.
   - تست bulk upsert، retry، DLQ و metrics.
4. **اصلاح پراکندگی گزارش‌ها**:
   - گزارش‌های `services/jooya_radar/reports/` به root `reports/` منتقل یا mirror شوند.
   - همه گزارش‌های بعدی دقیقاً الگوی `{JobName}Report-{Date}-{Time}.md` داشته باشند.

### 14.2 اقدامات میان‌مدت

1. تعیین تاریخ پایان compatibility window برای metadata split و cleanup ستون‌های legacy.
2. اجرای `EXPLAIN ANALYZE` واقعی برای frontier/core metadata query pathها در دیتای production-like.
3. تبدیل auth refresh storage در UI به cookie امن یا طراحی BFF.
4. افزودن dashboard برای auth failures، refresh reuse detection، API error event rate، crawl failure rate، queue depth و OpenSearch bulk failures.
5. تعریف runbook release: migration order، OpenAPI generation، UI contract check، smoke tests و rollback.

---

## 15) موجودی کامل 51 گزارش مطالعه‌شده و برداشت هرکدام

| # | فایل | برداشت دقیق |
|---:|---|---|
| 1 | `AuthDomainInfraReport-2026-05-18-06-35-35.md` | گزارش بسیار کوتاه درباره پیاده‌سازی مدل‌ها، repo/service، migration و token claims برای auth domain/infra. |
| 2 | `AuthMiddlewareReport-2026-05-18-06-45.md` | migration تست‌های auth middleware؛ پوشش login، token valid/expired/tampered، refresh rotation/reuse، private endpoint و admin role. |
| 3 | `AuthMigrationEnumFixReport-2026-05-18-07-09-58.md` | رفع خطای DuplicateObject در ENUM PostgreSQL با `create_type=False` و create/drop کنترل‌شده. |
| 4 | `AuthPasswordHardeningReport-2026-05-18-08-34-21.md` | جایگزینی SHA-256 بدون salt با PBKDF2-HMAC-SHA256، پشتیبانی legacy hash و auto rehash در login. |
| 5 | `AuthProfileEndpointsReport-2026-05-18-08-19-09.md` | افزودن `/auth/me`، update profile و change password با validation، audit log و revoke refresh tokenها. |
| 6 | `AuthUiLayerReport-2026-05-18-06-27-43.md` | پیاده‌سازی lifecycle کامل login/refresh/logout در UI، header Authorization، تفکیک public/private API و caveat localStorage. |
| 7 | `AuthWhitelistRedesignReport-2026-05-18-06-18-09.md` | بازطراحی whitelist احراز هویت و کاهش مسیرهای public به موارد لازم. |
| 8 | `BackpressureControllerReport-2026-05-05-09-27-11.md` | افزودن کنترل فشار برای کاهش overload و هماهنگی با worker/queue. |
| 9 | `ClientSchemaMigrationReport-2026-04-27-11-25-20.md` | migration client schema و هم‌ترازی TypeScript client با contract. |
| 10 | `CorrelationIdPropagationReport-2026-05-06-12-40-00.md` | propagation correlation id در مسیرهای مرتبط برای ردیابی بهتر عملیات. |
| 11 | `CorsFixReport-2026-04-29-10-05-52.md` | رفع ریشه‌ای بخشی از مشکل CORS و تاکید بر تنظیم deployment. |
| 12 | `CorsFrontendDiagnosticsReport-2026-05-05-07-37-21.md` | تحلیل دقیق base URL frontend، bypass proxy و علت failure browser؛ ارائه fix و recommendation عملیاتی. |
| 13 | `CrawlSchemaFixReport-2026-05-06-0910.md` | اصلاح schema مرتبط با crawl و سازگاری مسیرهای داده. |
| 14 | `DataRetentionPolicyReport-2026-05-06-06-55-53.md` | سیاست retention برای Mongo/Crawler/Radar، fingerprint lifecycle، Postgres jobs و پیشنهاد partition phase-2. |
| 15 | `DegradedStartupReport-2026-05-30-05-57-08.md` | مقاوم‌سازی startup برای حالت degraded و جلوگیری از شکست کامل در نبود dependency. |
| 16 | `EnumSyncReport-2026-04-27-11-33-27.md` | همگام‌سازی enumها بین لایه‌ها و کاهش mismatch قراردادی. |
| 17 | `FoldersAuditReport-2026-04-27-12-13-59.md` | ممیزی گزارش‌ها، آمار زبانی/موضوعی، عدم انطباق نام‌گذاری و پراکندگی گزارش‌ها. |
| 18 | `FrontierBulkUpsertReport-2026-04-27-12-00-52.md` | bulk upsert برای frontier و کاهش هزینه عملیات تکراری. |
| 19 | `FrontierIndexOptimizationReport-2026-05-06-080943.md` | تحلیل query pathهای frontier، بازطراحی index و runbook اندازه‌گیری latency/row scan. |
| 20 | `FullReport-2026-04-21.md` | گزارش پایه‌ی تحلیلی کل برنامه: crawler، Radar API، Radar UI، نقاط قوت/ضعف و پیشنهادها. |
| 21 | `HealthPageUXReport-2026-05-05-085615.md` | بهبود UX صفحه health و نمایش وضعیت سرویس‌ها. |
| 22 | `HealthStatusHelperReport-2026-04-27-11-44-27.md` | helper وضعیت health برای mapping یکپارچه statusها. |
| 23 | `JooyaCrawler-report.md` | گزارش فنی تفصیلی سرویس Crawler، اجزا، ذخیره‌سازی، parsing و رفتار runtime. |
| 24 | `JwtAuthRotationReport-2026-06-02-07-36-27.md` | جدیدترین و مهم‌ترین گزارش auth؛ JWT، refresh hash، rotation، reuse handling، حذف token ثابت و تست کامل Radar. |
| 25 | `LatencyAdaptiveWorkerManagerReport-2026-05-05-09-35-55.md` | مدیریت adaptive worker بر اساس latency برای کنترل فشار و پایداری crawl. |
| 26 | `MongoIndexAuditReport-2026-05-06-07-05-04.md` | ممیزی indexهای Mongo و مسیرهای query/retention. |
| 27 | `MongoPartialIndexCompatibilityReport-2026-05-06-09-13-24.md` | بررسی سازگاری partial indexهای Mongo با نسخه/رفتار محیط. |
| 28 | `ObservabilityDashboardReport-2026-05-18-05-31-26.md` | پیاده‌سازی/بهبود dashboard observability برای وضعیت سیستم. |
| 29 | `OpenSearchIndexerReport-2026-05-30-06-06-52.md` | تولیدی‌سازی indexer با bulk، retry، DLQ، idempotency، structured logs و Prometheus metrics. |
| 30 | `PageMetadataSplitReport-2026-05-30-05-45-30.md` | split داده‌های core metadata و analytics برای کاهش write amplification و بهبود hot pathهای dedup. |
| 31 | `PostgresLanguageConfidenceFixReport-2026-04-29-10-21-10.md` | اصلاح confidence زبان در PostgreSQL و هم‌ترازی schema. |
| 32 | `PostgresSpamColumnsReport-2026-04-29-10-35-00.md` | افزودن/اصلاح ستون‌های spam برای metadata و کیفیت محتوا. |
| 33 | `QueueSoTReport-2026-04-27-11-41-54.md` | تثبیت single source of truth برای queue/frontier. |
| 34 | `RadarAlembicBootstrapReport-2026-05-06-120000.md` | bootstrap Alembic برای Radar و formalization migrationها. |
| 35 | `RadarTestingLayersReport-2026-05-30-06-23-06.md` | تفکیک/تقویت لایه‌های تست Radar و افزایش قابلیت اطمینان regression. |
| 36 | `RadarTypeRefactorReport-2026-04-27-11-16-26.md` | refactor typeهای Radar برای هم‌ترازی بهتر domain/API/UI. |
| 37 | `RadarUiTypeSyncReport-2026-04-27-11-09.md` | sync typeهای UI با Radar/OpenAPI. |
| 38 | `RateLimitMiddlewareReport-2026-05-05-092144.md` | افزودن middleware rate limiting؛ ریسک تولیدی: in-memory بودن. |
| 39 | `ReportsDeepReviewReport-2026-04-27-12-29-58.md` | بازبینی عمیق گزارش‌ها، timeline اولیه، وضعیت محورها و gapهای باز. |
| 40 | `ReportsMasterAuditReport-2026-05-06-08-40-10.md` | audit جامع‌تر گزارش‌ها تا 2026-05-06 و دسته‌بندی معماری/API/DB/UI/security. |
| 41 | `SchedulerRoutesUoWReport-2026-04-27-1210.md` | انتقال routeهای scheduler/discovery به Unit of Work و گسترش تست dependency. |
| 42 | `SourceDetailNavigationReport-2026-05-05-07-55.md` | بهبود navigation صفحه جزئیات source. |
| 43 | `SourcesPageEditConstraintsReport-2026-04-27-114954.md` | محدودیت‌ها و validationهای edit در صفحه sources. |
| 44 | `SourcesSortingReport-2026-05-05-08-47-12.md` | sorting پایدار sourceها و تست مرتبط. |
| 45 | `StorageReport-2026-04-21.md` | گزارش پایه storage: PostgreSQL، MongoDB، مدل‌ها، جریان داده و ریسک‌های ذخیره‌سازی. |
| 46 | `UiLoginI18nUpgradeReport-2026-05-18-07-22-26.md` | ارتقای login UI و i18n متن‌ها/رفتارها. |
| 47 | `WorkerSupervisorReport-2026-05-06-062718.md` | supervisor برای workerها و پیشنهاد runtime check. |
| 48 | `api_error_events_retention_policy.md` | سیاست نگهداری خطاهای API، داده‌های ذخیره‌شده و کنترل privacy/security. |
| 49 | `jooya_radar-report.md` | گزارش فنی سرویس Radar شامل entrypoint، config، routes، domain، infra، workers و operations. |
| 50 | `radar_error_response_report.md` | تثبیت قرارداد ErrorResponse و handlerهای خطای یکنواخت. |
| 51 | `trace_id_middleware_report.md` | تولید/اعتبارسنجی trace_id، اتصال به log/error response و تست‌های مربوط. |

---

## 16) نتیجه نهایی

بر اساس تمام گزارش‌های موجود، Jooya اکنون یک سامانه‌ی نسبتاً کامل و چندلایه است که از تحلیل اولیه فراتر رفته و بخش‌های مهم تولیدی‌سازی را طی کرده است: contract یکپارچه، auth جدی‌تر، trace/error استاندارد، UI مدیریتی، retention، index optimization، OpenSearch indexer، metadata split و observability. مهم‌ترین نقطه قوت سیستم **پوشش تدریجی و مستندسازی‌شده‌ی concernهای واقعی production** است. مهم‌ترین نقطه ضعف فعلی **باقی‌ماندن چند ریسک عملیاتی و تستی** است، مخصوصاً Crawler full test failures، rate limiter حافظه‌ای، و نیاز به smoke/baseline واقعی برای OpenSearch و indexهای DB.

اگر بخواهیم وضعیت را عددی و عملیاتی بیان کنیم:

- **Radar API/Auth**: آماده‌تر و تست‌شده‌تر؛ وضعیت خوب، با ریسک rate-limit و production hardening.
- **Radar UI**: قابل استفاده و contract-aware؛ وضعیت خوب، با caveat امنیتی localStorage و نیاز به تست deployment/CORS.
- **Crawler**: توانمند و عمیق، اما هنوز نیازمند triage تست‌های کامل و runtime validation بیشتر.
- **Storage/Indexing**: طراحی رو به بلوغ، ولی نیازمند benchmark واقعی و cleanup پنجره‌های سازگاری.
- **Observability**: پایه‌ی خوب دارد؛ باید metricهای دقیق‌تر برای مسیرهای failure/queue/indexing تکمیل شود.


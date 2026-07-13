# SystemDeepReviewReport-2026-07-13-09-48-57

## 1. دامنه، روش و خلاصه مدیریتی

این گزارش یک مرور عمیق مخزن Jooya در تاریخ 2026-07-13 است. هدف، استخراج معماری کل سیستم، قابلیت‌ها، نقاط قوت و ضعف، ثبات احتمالی، تاب‌آوری احتمالی و بلوغ پروژه است. بررسی بر اساس خواندن ساختار مخزن، READMEها، Docker Compose، قرارداد OpenAPI، مدل‌های دامنه، مسیرهای API، منطق crawler، تست‌ها، migrationها، monitoring و گزارش‌های قبلی انجام شد.

**جمع‌بندی کوتاه:** Jooya یک سامانه چندسرویسی برای مدیریت منابع، برنامه‌ریزی خزش، خزش وب، ذخیره محتوای خام، آماده‌سازی داده برای ایندکس و مشاهده‌پذیری است. هسته آن از سه بخش اصلی تشکیل شده است: Radar API/Workers، JooyaCrawler و Radar UI. بلوغ پروژه برای یک MVP پیشرفته یا early-production داخلی «متوسط رو به خوب» ارزیابی می‌شود، اما برای production عمومی و پرترافیک هنوز نیازمند سخت‌سازی عملیاتی، امنیتی، migration/CI کامل، تست یکپارچه با دیتابیس واقعی، مدیریت secrets، HA و runbookهای عملیاتی است.

## 2. نقشه کلان سیستم

### 2.1 اجزای اصلی

| جزء | مسیر | نقش | فناوری‌های اصلی |
| --- | --- | --- | --- |
| Radar API | `services/jooya_radar/radar` | API مدیریتی، auth، منابع، scheduler، stats، robots، discovery، health | FastAPI، SQLAlchemy، Alembic، PostgreSQL |
| Radar workers | `services/jooya_radar/radar/workers` | اجرای چرخه‌های زمان‌بندی، refresh robots، محاسبه آمار، maintenance | Python worker loop، repositories، UoW |
| JooyaCrawler | `services/JooyaCrawler/crawler` | خزش async، fetch، parsing، queue consumption، ذخیره Mongo/Postgres، metrics | asyncio، httpx، Tortoise ORM، MongoDB، Prometheus |
| Radar UI | `services/jooya_radar_ui/src` | پنل React برای مدیریت و مشاهده منابع، frontier، health، stats و scheduler | React، Vite، TypeScript، Tailwind، Recharts |
| OpenSearch indexer | `services/opensearch_indexer.py` | آماده‌سازی/ارسال داده به OpenSearch | Python، OpenSearch |
| Infra compose | `core/docker-compose.yml` | اجرای PostgreSQL، MongoDB، Radar، UI، Crawler، Prometheus، Loki، Grafana، OpenSearch | Docker Compose |
| Monitoring configs | `monitoring/*` | Prometheus/Loki/Promtail config | Prometheus، Loki، Grafana |
| API contract | `contracts/api/v1/openapi.json` | قرارداد OpenAPI مبنای تولید TypeScript types | OpenAPI |

### 2.2 جریان داده اصلی

1. کاربر یا ادمین از Radar UI/API یک Source ایجاد یا فعال می‌کند.
2. Radar Scheduler بر اساس seed، sitemap، policy، depth، اولویت و محدودیت‌ها URLها را در `urls_frontier` زمان‌بندی می‌کند.
3. JooyaCrawler از frontier وظیفه می‌گیرد، robots و policy را بررسی می‌کند، URL را fetch می‌کند، HTML/XML/feed/sitemap را تشخیص می‌دهد و محتوا را پردازش می‌کند.
4. HTML خام و metadata در MongoDB و داده‌های تصمیم/metadata/outbound/error در PostgreSQL ذخیره می‌شود.
5. metrics در Prometheus قابل scrape است و داشبورد/لاگ با Grafana/Loki پوشش داده می‌شود.
6. OpenSearch و OpenSearch Dashboards برای لایه search/indexing در compose آماده شده‌اند.

## 3. ویژگی‌های استخراج‌شده

### 3.1 Radar API و دامنه مدیریتی

- معماری لایه‌ای دارد: `api/routes` برای HTTP، `domain/services` برای منطق دامنه، `infra/repositories` برای persistence و `unit_of_work.py` برای تراکنش.
- مسیرهای اصلی شامل auth، health، sources، discovery، scheduler، stats و debug هستند.
- مدل‌های دامنه شامل Source، UrlFrontier، RobotsCache، SourceStats، User، AuthRefreshToken، AuthAuditLog و ApiErrorEvent هستند.
- Source از نوع WEBSITE/RSS/API پشتیبانی می‌کند و seed، sitemap، language، category، priority، active flag و crawl_policy دارد.
- Frontier وضعیت‌های PENDING، SCHEDULED، IN_PROGRESS، DONE، FAILED و SKIPPED_ROBOTS دارد.
- TaskKind برای PAGE، SITEMAP_INDEX و SITEMAP_URLSET تعریف شده است.
- API پاسخ‌های خطا را به contract واحد ErrorResponse تبدیل می‌کند و trace_id را propagate می‌کند.
- خطاهای API با sanitization و retention سی‌روزه در `api_error_events` ذخیره می‌شوند.
- CORS قابل تنظیم و در dev دارای originهای رایج localhost است.
- auth به صورت default-deny در FastAPI dependency تعریف شده و مسیرهای exempt قابل پیکربندی هستند.

### 3.2 Authentication و امنیت API

- JWT access/refresh با HMAC-SHA256 دستی پیاده‌سازی شده و claimهای sub، role، token_type، jti، iss، aud، iat، nbf و exp اعتبارسنجی می‌شوند.
- refresh token در DB به صورت HMAC hash ذخیره می‌شود، نه plaintext.
- password hashing با PBKDF2-SHA256 و 600,000 iteration انجام می‌شود.
- hashهای قدیمی sha256 یا بدون prefix در مسیر login قابلیت rehash شدن به PBKDF2 دارند.
- refresh rotation، reuse grace و revoke-all-on-reuse در تنظیمات دیده می‌شود.
- audit log برای رخدادهای auth وجود دارد.
- ریسک مهم: مقدار پیش‌فرض `JWT_SECRET_KEY=change-me` برای production ناامن است و نیازمند fail-fast در ENV production است.
- ریسک مهم: rate limiter در حافظه process نگهداری می‌شود؛ برای multi-process/pod enforce سراسری ندارد.

### 3.3 Scheduler، Frontier و Robots

- scheduler محدودیت‌هایی مثل per-source seed/recrawl، global limit، max frontier per source و retention دارد.
- frontier دارای unique constraint روی url/source/task_kind و indexهای ترکیبی برای source/status/scheduled و source/depth/status است.
- robots cache با host، robots_txt، fetched_at، expires_at، crawl_delay، is_valid و parse_error مدل شده است.
- crawler و radar هر دو منطق مربوط به robots/policy دارند؛ این موضوع از نظر consistency باید با قرارداد دقیق نگه داشته شود.
- reschedule seeds از route اختصاصی source قابل فراخوانی است.

### 3.4 JooyaCrawler

- معماری async و event-driven دارد و از asyncio/httpx استفاده می‌کند.
- WorkerPoolController امکان scale up/down workerها را بر اساس lag و latency p95 فراهم می‌کند.
- startup mode شامل strict و degraded است؛ در degraded، schema readiness retry می‌شود و پس از آماده شدن schema workerها start می‌شوند.
- queue connection retry با backoff دارد.
- queue monitor پس از خطاهای متوالی reconnect می‌کند و در صورت شکست مکرر خود را disable می‌کند.
- fetch دارای محدودیت MAX_DOWNLOAD_BYTES/MAX_DOWNLOAD_MB است و default امن 2MiB دارد.
- پردازش HTML در process pool انجام می‌شود تا CPU-bound parsing event loop را بلاک نکند.
- یک ThreadPool/sem برای GPU inference در کد دیده می‌شود، هرچند میزان استفاده و readiness آن باید بیشتر بررسی شود.
- content-type و body-size guard وجود دارد؛ non-HTML و large bodies metric می‌خورند.
- XML/feed/sitemap detection و parsing وجود دارد.
- extraction pipeline شامل block ranking، content features، page detection، domain profiles، quality adapter/normalizer، sentence ranker و near-dedup است.
- تصمیم‌گیری indexability/quality/duplicate در decision engine انجام می‌شود.
- outbound links، page metadata، page decisions و crawl error logs مدل شده‌اند.
- backpressure، p95 latency، target concurrency، duplicate ratio، indexability ratio و language confidence در metrics دیده می‌شود.

### 3.5 Storage و persistence

- PostgreSQL برای Radar source/frontier/stats/auth/audit/API errors و بخش‌هایی از crawler metadata استفاده می‌شود.
- MongoDB برای ذخیره HTML خام و snapshotهای حجیم crawler استفاده می‌شود.
- OpenSearch برای search/index layer در compose حاضر است.
- Alembic برای Radar وجود دارد و 6 migration version شناسایی شد.
- crawler همچنان از Tortoise ORM و init خودکار schema استفاده می‌کند؛ این برای سرعت MVP خوب است اما برای production بهتر است migration explicit و reproducible باشد.
- قرارداد داده در `data_contract.md` و schema dump در Radar وجود دارد؛ این نشانه مثبت governance است.

### 3.6 UI و قرارداد API

- UI با React/Vite/TypeScript ساخته شده است.
- OpenAPI types از `contracts/api/v1/openapi.json` تولید می‌شود.
- script `check:types` drift تولید types را با git diff کنترل می‌کند.
- صفحات UI شامل Overview، Sources، SourceDetail، Frontier، Discovery، Scheduler، Stats، Health و UrlInspector هستند.
- کامپوننت‌های مشترک برای MetricCard، StatusBadge، ErrorState، LoadingState، PageHeader و PaginationControls وجود دارد.
- i18n فارسی/انگلیسی یا حداقل لایه ترجمه در `i18n.tsx` دیده می‌شود.
- تست UI بسیار محدود است: فقط یک تست sorting شناسایی شد.

### 3.7 Observability

- Prometheus برای crawler metrics وجود دارد.
- Loki/Promtail/Grafana در compose آمده‌اند.
- داشبورد JSON محتوایی crawler در مسیر monitoring crawler وجود دارد.
- API error events، trace_id middleware، sanitized persistence و retention سی‌روزه نشانه‌های خوب مشاهده‌پذیری هستند.
- ریسک: compose برای Grafana پسورد پیش‌فرض admin/admin دارد.
- ریسک: alert rules یا SLO/SLI formal در مخزن برجسته نیست؛ dashboards وجود دارد اما production alerting کامل دیده نشد.

### 3.8 تست‌ها و کیفیت

- 51 تست Python برای Radar و Crawler شناسایی شد و 1 تست UI TypeScript وجود دارد.
- تست‌های crawler موضوعات خوبی را پوشش می‌دهند: content quality، worker، worker fetch، XML processing، robots، extraction regression، opensearch indexer، schema sync، Mongo index audit، queue manager و error resilience.
- تست‌های Radar موضوعات API schema contract، CORS، auth middleware، auth password hashing، scheduler، sources، stats، robots و migration compatibility را پوشش می‌دهند.
- با وجود تست‌های متعدد، ریسک باقی است: اجرای full integration با PostgreSQL/Mongo/OpenSearch واقعی و CI رسمی در فایل‌های بررسی‌شده به وضوح دیده نشد.

## 4. ارزیابی ثبات احتمالی

### 4.1 امتیاز کلی ثبات: 6.8 از 10

**نقاط مثبت:**
- مرزبندی مناسب سرویس‌ها و لایه‌ها.
- schema/model نسبتاً صریح برای Radar.
- وجود migrationهای Alembic در Radar.
- تست‌های قابل توجه در Python.
- retry/backoff برای queue connection.
- degraded startup برای کاهش hard failure هنگام آماده نبودن schema.
- metrics غنی در crawler.
- error contract واحد و trace_id.

**عوامل کاهش ثبات:**
- rate limiting در حافظه و غیرسراسری.
- crawler schema auto-init/Tortoise در کنار Radar Alembic؛ دو سبک migration می‌تواند drift ایجاد کند.
- external networks در compose باید از قبل وجود داشته باشند؛ bootstrapping محیط تازه ممکن است fail شود.
- secrets پیش‌فرض در config/compose برای production امن نیستند.
- UI تست بسیار محدود دارد.
- نبود نشانه‌های واضح CI/CD و smoke tests end-to-end.
- OpenSearch volume روی مسیر absolute `/opt/jooya/data/opensearch` است؛ portability محیط توسعه/CI را کاهش می‌دهد.

## 5. ارزیابی تاب‌آوری احتمالی

### 5.1 امتیاز کلی تاب‌آوری: 6.5 از 10

**تاب‌آوری موجود:**
- `restart: unless-stopped` برای سرویس‌های compose.
- retries و exponential-ish backoff در اتصال queue crawler.
- degraded startup و retry schema readiness.
- queue monitor با reconnect بعد از خطاهای پی‌درپی.
- body size limit و skip non-html برای کنترل مصرف منابع.
- process pool برای parsing و کاهش blocking.
- dynamic worker scaling بر اساس lag/latency.
- robots fail-open/fail-closed metrics و policy.
- retention برای frontier/stats/API errors.

**محدودیت‌های تاب‌آوری:**
- تک‌نمونه بودن Postgres/Mongo/OpenSearch در compose؛ HA/replication/sharding دیده نمی‌شود.
- backpressure در سطح worker/metrics وجود دارد اما در سطح کل سامانه و service mesh/queue broker توزیع‌شده نیست.
- absence واضح از dead-letter queue رسمی یا retry budget دقیق برای frontier شکست‌خورده.
- عدم وجود circuit breaker رسمی برای منابع خارجی.
- lack واضح از backup/restore scripts و disaster recovery runbook.
- rate limiter local در multi-instance بی‌اثر می‌شود.
- Docker healthcheck فقط برای OpenSearch دیده شد؛ Radar/Crawler/Mongo/Postgres healthcheck compose-level کامل ندارند.

## 6. ارزیابی بلوغ پروژه

### 6.1 امتیاز کلی بلوغ: 6.7 از 10

| حوزه | امتیاز | تحلیل |
| --- | ---: | --- |
| معماری | 7.5 | تفکیک سرویس‌ها، لایه‌بندی، قرارداد API و domain models مناسب است. |
| کیفیت کد | 6.8 | ساختار خوب است؛ اما چند سبک persistence و TODOهای production وجود دارد. |
| تست | 6.5 | تست Python خوب، UI کم، integration/CI نامشخص. |
| امنیت | 6.0 | auth و hashing خوب؛ secrets/defaults/rate-limit production نیازمند سخت‌سازی. |
| عملیات | 6.2 | compose و monitoring وجود دارد؛ HA، backup، alerting و healthcheck کامل نیست. |
| مشاهده‌پذیری | 7.2 | metrics و logs خوب؛ SLO/alerts رسمی کمتر دیده می‌شود. |
| داده و migration | 6.4 | Radar Alembic خوب؛ crawler auto schema برای production ضعیف‌تر است. |
| مستندسازی | 7.0 | READMEها و گزارش‌های زیاد؛ نیاز به runbook و architecture decision records دارد. |

## 7. ریسک‌های اصلی به ترتیب اولویت

1. **امنیت production secrets:** `JWT_SECRET_KEY=change-me`، Grafana admin/admin و احتمال وجود `.env` با secretهای ضعیف باید fail-fast یا secret manager شوند.
2. **عدم HA و DR:** دیتابیس‌ها و OpenSearch single-node هستند و backup/restore رسمی دیده نشد.
3. **drift دیتابیس:** Radar با Alembic و crawler با auto-init/Tortoise می‌تواند ناسازگاری schema ایجاد کند.
4. **rate limit local:** در scale افقی API قابل اتکا نیست.
5. **کمبود integration CI:** بدون اجرای مکرر تست‌ها روی Postgres/Mongo/OpenSearch واقعی، regressionهای عملیاتی پنهان می‌مانند.
6. **compose bootstrap:** external networks و absolute volume path اجرای clean-room را شکننده می‌کند.
7. **UI coverage پایین:** خطاهای UX/API contract در UI ممکن است دیر شناسایی شوند.
8. **نبود healthcheck کامل:** restart policy بدون healthcheck عملیاتی کافی نیست.
9. **عدم formal SLO/alerting:** metrics زیاد است ولی تبدیل به alert/runbook کامل نشده است.
10. **ظرفیت‌سنجی نامشخص:** مقادیر worker، OpenSearch heap، pool sizes و limits به load test مستند نیاز دارند.

## 8. پیشنهادهای عملیاتی و فنی

### 8.1 کوتاه‌مدت، اولویت بالا

- در production اگر `JWT_SECRET_KEY` مقدار پیش‌فرض است، startup را fail کنید.
- پسورد Grafana و secretهای compose را از env/secret manager امن بخوانید.
- برای Radar/Crawler/Postgres/Mongo healthcheck compose اضافه کنید.
- external networkها را یا در bootstrap script بسازید یا compose را self-contained کنید.
- CI حداقلی اضافه کنید: Python unit tests، UI build/typecheck، OpenAPI type drift check.
- یک smoke test end-to-end با docker compose تعریف کنید: create source → schedule → dequeue/fetch mocked → stats.

### 8.2 میان‌مدت

- rate limiter را به Redis/Postgres-backed shared limiter منتقل کنید.
- migrationهای crawler را از auto-init به migration versioned منتقل کنید یا مالکیت schema را کاملاً به Alembic بسپارید.
- dead-letter/retry budget برای frontier failures تعریف کنید.
- backup/restore scripts برای Postgres، Mongo و OpenSearch snapshot بنویسید.
- alert rules برای queue lag، error rate، crawler failure، API 5xx، DB connection failure و disk pressure اضافه کنید.
- test coverage UI را برای صفحات اصلی و client error handling افزایش دهید.

### 8.3 بلندمدت

- HA برای PostgreSQL/Mongo/OpenSearch و deploy production روی orchestrator مثل Kubernetes یا Nomad.
- ADRها برای تصمیم‌های کلیدی: Postgres+Mongo، frontier ownership، indexing pipeline، auth strategy، migration strategy.
- load test و capacity model برای worker count، pool sizes، OpenSearch heap، DB indexes و retention.
- جداسازی دقیق bounded contextهای Radar/Crawler/Indexer و event contract پایدار بین آن‌ها.

## 9. نتیجه‌گیری

پروژه Jooya از نظر معماری، دامنه crawler و مشاهده‌پذیری از یک MVP ساده فراتر رفته و نشانه‌های جدی مهندسی دارد: قرارداد OpenAPI، لایه‌بندی Radar، migration، تست‌های متعدد Python، metrics گسترده crawler، trace_id و auth قابل قبول. با این حال production-readiness کامل هنوز اثبات نشده است؛ مهم‌ترین فاصله‌ها مربوط به secret management، HA/DR، CI یکپارچه، migration یکدست، rate limiting توزیع‌شده، healthcheckها و runbookهای عملیاتی است.

**برآورد نهایی:** مناسب برای محیط توسعه، staging و MVP کنترل‌شده؛ نیازمند سخت‌سازی پیش از استفاده production عمومی یا خزش در مقیاس بالا.

# ComprehensiveIssuesAuditReport - 2026-06-20 11:07:03 UTC

## 1) هدف و دامنه بررسی

این گزارش یک ممیزی جزءبه‌جزء و سپس کل‌نگر از برنامه Jooya است. بررسی بر اساس سه منبع انجام شد:

1. مرور گزارش‌های قبلی موجود در پوشه `reports/` ریشه پروژه.
2. مرور کد سرویس‌های اصلی شامل `jooya_radar`، `JooyaCrawler`، `jooya_radar_ui`، `opensearch_indexer.py`، `core/docker-compose.yml` و تنظیمات monitoring.
3. اجرای چک‌های برنامه‌ای برای تشخیص وضعیت فعلی تست‌ها و build.

دسته‌بندی اولویت‌ها:

- **بحرانی**: ریسک مستقیم برای امنیت، از دست رفتن داده، عدم امکان اتکای production، یا شکست مسیر اصلی سرویس.
- **مهم**: مشکل جدی پایداری، کیفیت داده، نگهداشت، scalability یا تست‌پذیری که فوراً production را نابود نمی‌کند ولی هزینه عملیاتی بالایی دارد.
- **اولویت پایین**: بهبودهای کیفی، فنی، مستندسازی یا بدهی فنی قابل زمان‌بندی.

## 2) چک‌های اجراشده در این ممیزی

| دستور | نتیجه | برداشت |
|---|---:|---|
| `python -m pytest services/jooya_radar/test -q` | موفق: `74 passed, 1 warning` | وضعیت Radar API از نظر suite فعلی قابل قبول است. |
| `python -m pytest services/JooyaCrawler/tests -q` | ناموفق: `7 failed, 149 passed, 17 warnings` | Crawler هنوز چند ناسازگاری تست/رفتار دارد و suite کامل سبز نیست. |
| `cd services/jooya_radar_ui && npm test -- --run` | ناموفق: script تست وجود ندارد | UI فاقد script تست استاندارد است، هرچند فایل test در سورس وجود دارد. |
| `cd services/jooya_radar_ui && npm run build` | موفق با هشدار chunk بزرگ | build تولیدی UI موفق است، ولی bundle اصلی بزرگ‌تر از threshold پیش‌فرض Vite است. |
| `rg ... TODO/FIXME/security-sensitive patterns ...` | یافته‌های متعدد | چند ریسک security/ops مثل secret پیش‌فرض، localStorage refresh token، rate limit حافظه‌ای، Grafana admin/admin و OpenSearch security disabled دیده شد. |

## 3) خلاصه مدیریتی مشکلات

### 3.1 بحرانی

1. **secret پیش‌فرض JWT برابر `change-me` است و در compose مقدار `JWT_SECRET_KEY` به Radar تزریق نشده است.** اگر محیط production بدون override بالا بیاید، جعل JWT ممکن می‌شود.
2. **کاربر ادمین seed شده با رمز پیش‌فرض `1234` ایجاد می‌شود.** اگر تغییر رمز اجباری/فرایند bootstrap دقیق رعایت نشود، سطح حمله بسیار جدی است.
3. **OpenSearch در compose با security plugin غیرفعال اجرا می‌شود.** حتی با bind به localhost، در deployment واقعی یا خطای شبکه‌ای می‌تواند منبع افشای داده و دستکاری index باشد.
4. **Grafana با `admin/admin` در compose اجرا می‌شود.** این credential پیش‌فرض برای هر محیط غیرمحلی خطرناک است.
5. **suite کامل Crawler شکست دارد.** شکست‌ها در decision engine، استخراج متن، robots و پردازش XML نشان می‌دهند بخشی از رفتارهای اصلی crawler یا تست‌های آن با کد فعلی همگام نیست.
6. **وابستگی جدی به متغیرهای محیطی بدون fail-fast کافی برای secretهای production دیده می‌شود.** Radar در سطح config مقدار امن اجباری نمی‌کند.

### 3.2 مهم

1. **Rate limiting در حافظه و با کل token به عنوان identity انجام می‌شود.** این هم multi-replica را پوشش نمی‌دهد و هم از نظر نگهداشت memory/حساسیت داده مناسب production نیست.
2. **Refresh token در UI داخل `localStorage` نگهداری می‌شود.** XSS می‌تواند refresh token بلندمدت را سرقت کند.
3. **ثبت خطای API در مسیر request و purge در هر خطا انجام می‌شود.** در طوفان خطا می‌تواند باعث فشار DB و latency شود.
4. **CORS در production در صورت خالی بودن originها عملاً بسته است، اما compose مقدار `CORS_ALLOW_ORIGINS` را به Radar پاس نمی‌دهد.** احتمال mismatch runtime بین UI و API وجود دارد.
5. **UI script تست ندارد.** با وجود test file، CI نمی‌تواند تست را با دستور استاندارد اجرا کند.
6. **bundle اصلی UI بزرگ است و code splitting ندارد.** هشدار Vite نشان‌دهنده نیاز به split کردن routeها/chunkهاست.
7. **OpenSearch indexer هنوز default queue source برابر `stdin-jsonl` دارد و اتصال واقعی به queue عملیاتی در compose دیده نمی‌شود.** این یعنی indexer production wiring کامل نیست.
8. **گزارش‌ها در چند مسیر پراکنده‌اند.** گزارش‌های `services/jooya_radar/reports/` خارج از root `reports/` هستند و استاندارد کاربر را نقض می‌کنند، هرچند قدیمی بودن برخی قابل اغماض است.

### 3.3 اولویت پایین

1. هشدارهای deprecation در Crawler شامل `uvloop.install()` و Tortoise field options.
2. نام‌گذاری ناسازگار `JOYA_BOT_USER_AGENT` در برابر Jooya.
3. نبود snapshot/screenshot برای تغییرات UI در این ممیزی، چون تغییر runnable UI انجام نشده است.
4. نبود ماتریس رسمی ownership برای schema contract بین root `contracts` و UI contract copy.
5. وجود گزارش‌های قدیمی بدون الگوی جدید؛ طبق دستور کاربر اشکالی ندارد، اما برای جست‌وجو و اتوماسیون بهتر است index شوند.

---

## 4) بررسی جداگانه سرویس‌ها

## 4.1 سرویس Radar API (`services/jooya_radar`)

### وضعیت مثبت

- تست‌های فعلی Radar سبز هستند: `74 passed, 1 warning`.
- معماری FastAPI با routeهای health/auth/sources/discovery/scheduler/stats/debug تفکیک شده است.
- قرارداد خطا، trace id و ثبت خطاها نسبت به گزارش‌های قبلی بالغ‌تر شده‌اند.
- auth از token ثابت قدیمی به JWT، refresh rotation و dependency-based authorization مهاجرت کرده است.

### مشکلات بحرانی Radar API

#### R-CR-01: مقدار پیش‌فرض ناامن برای `JWT_SECRET_KEY`

**شواهد:** در config مقدار `jwt_secret_key` برابر `change-me` است. در `core/docker-compose.yml` نیز متغیر `JWT_SECRET_KEY` برای سرویس Radar پاس داده نشده است.

**اثر:** اگر سرویس در محیطی غیرمحلی با همین default بالا بیاید، attacker می‌تواند با دانستن secret پیش‌فرض، token معتبر بسازد. این مشکل به‌خصوص چون routeهای حساس با JWT محافظت می‌شوند، critical است.

**پیشنهاد:**

- در production اگر `ENV` برابر `prod/production` باشد و secret خالی، کوتاه یا `change-me` باشد، startup fail شود.
- در compose، `JWT_SECRET_KEY` اجباری و از secret manager یا `.env` امن تزریق شود.
- حداقل طول secret و entropy check اضافه شود.

#### R-CR-02: seed ادمین با رمز پیش‌فرض `1234`

**شواهد:** migration کاربران، user `admin` را با `hash_password("1234")` seed می‌کند و `must_change_password=true` می‌گذارد.

**اثر:** اگر endpoint login قبل از تغییر رمز یا policy اجباری دور زده شود، credential پیش‌فرض ریسک جدی است. حتی با `must_change_password`، وجود credential عمومی در DB و audit سطح حمله را بالا می‌برد.

**پیشنهاد:**

- رمز اولیه از متغیر محیطی/secret یک‌بارمصرف خوانده شود.
- در production اگر secret ادمین bootstrap وجود نداشت، seed انجام نشود یا startup fail شود.
- migration نباید به سرویس application برای hash وابسته باشد؛ بهتر است seed در command/bootstrap جداگانه انجام شود.

#### R-CR-03: auth gate سراسری باید دائماً با exempt pathها تست شود

**شواهد:** `create_app` dependency عمومی `require_authenticated_api_user` دارد و exempt pathها از config می‌آیند. مسیرهای exempt شامل health/login/refresh/logout/openapi هستند.

**اثر:** خطای کوچک در exempt path می‌تواند یا مسیر عمومی ناخواسته باز کند یا endpointهای ضروری health/login را ببندد.

**پیشنهاد:** تست contract برای تمام pathهای OpenAPI اضافه شود: public/private بودن هر route باید صریحاً snapshot شود.

### مشکلات مهم Radar API

#### R-MJ-01: rate limiter حافظه‌ای و غیرقابل اتکا در multi-replica

**شواهد:** در `main.py` خود کد TODO دارد که limiter باید با backend مشترک مثل Redis جایگزین شود.

**اثر:** در چند worker/pod، هر instance quota جدا دارد؛ attacker با پخش درخواست بین replicaها محدودیت را دور می‌زند. همچنین map/deque حافظه‌ای با cardinality بالای token/IP/path رشد می‌کند.

**پیشنهاد:** Redis-backed sliding window/token bucket، hash کردن token identity، TTL واقعی برای keyها و metric برای dropped/allowed requests.

#### R-MJ-02: ذخیره خطا و purge در مسیر request

**شواهد:** `_record_api_error_event` در هر 4xx/5xx session باز می‌کند، event می‌نویسد، purge retention را اجرا می‌کند و commit می‌زند.

**اثر:** در flood خطا، DB write amplification ایجاد می‌شود. purge در هر خطا به جای job دوره‌ای هزینه را بالا می‌برد.

**پیشنهاد:**

- purge به maintenance worker منتقل شود.
- writeها batch/async queue شوند.
- برای error eventها sampling/rate limit جداگانه تعریف شود.

#### R-MJ-03: CORS production wiring ناقص در compose

**شواهد:** config از `CORS_ALLOW_ORIGINS` پشتیبانی می‌کند، اما compose برای Radar آن را تزریق نمی‌کند.

**اثر:** در production با `ENV` غیر dev و origin خالی، UI ممکن است به API دسترسی نداشته باشد. در dev هم اگر env اشتباه باشد، رفتار CORS غیرمنتظره می‌شود.

**پیشنهاد:** اضافه کردن `CORS_ALLOW_ORIGINS` و `CORS_ALLOW_CREDENTIALS` به compose و check alignment.

#### R-MJ-04: `auth/logout` در exempt pathهاست

**شواهد:** مقدار پیش‌فرض `AUTH_EXEMPT_PATHS` شامل `auth/logout` است.

**اثر:** logout با refresh token در body انجام می‌شود و ممکن است عمومی بودن آن قابل توجیه باشد، اما از نظر policy باید صریحاً تصمیم‌گیری شود. اگر endpoint در آینده به access-token user context وابسته شود، exempt بودن ریسک regression ایجاد می‌کند.

**پیشنهاد:** contract auth routeها با rationale مستند شود؛ logout یا با refresh-only public بماند یا protected شود.

### مشکلات اولویت پایین Radar API

- نبود health depth رسمی برای dependencyهای search/mongo/crawler؛ health فعلی بیشتر روی API/DB متمرکز است.
- OpenAPI path root `/` بیرون از prefix است و باید policy auth آن روشن باشد.
- naming برخی envها مانند `JOYA_BOT_USER_AGENT` بهتر است با نام پروژه همگام شود.

---

## 4.2 سرویس JooyaCrawler (`services/JooyaCrawler`)

### وضعیت مثبت

- Crawler دارای معماری نسبتاً غنی برای frontier، robots، parsing، quality decision، near-dedup، sitemap/feed processing، storage در Mongo/Postgres و metrics است.
- worker supervisor، degraded startup، backpressure و latency adaptive behavior در گزارش‌های قبلی بهبود یافته‌اند.
- 149 تست از 156 تست فعلی پاس شده‌اند.

### مشکلات بحرانی Crawler

#### C-CR-01: suite کامل Crawler شکست دارد

**شواهد اجرای فعلی:** `7 failed, 149 passed, 17 warnings`.

شکست‌ها:

1. `test_decision_engine.py::test_make_page_decision_returns_high_for_article_with_strong_quality_signals`
   - انتظار `decision:v3` ولی خروجی `decision:v5` است.
2. `test_decision_engine.py::test_make_page_decision_returns_medium_for_borderline_article`
   - انتظار `MEDIUM` ولی خروجی `LOW` است.
3. `test_html_extractor.py::test_extract_text_preserves_line_breaks_between_sentences`
   - newline بین جمله‌ها حفظ نشده است.
4. `test_robots.py::test_robots_disallow_rules_enforced[asyncio]` و `[trio]`
   - تست با semantics قدیمی bool نوشته شده، اما `is_allowed` اکنون `RobotsResult` برمی‌گرداند؛ چون object truthy است، `not result` false نمی‌شود.
5. `test_worker_xml_processing.py::test_process_url_uses_xml_path_and_bypasses_html_parser[asyncio]` و `[trio]`
   - dummy robots فاقد `fail_mode` است و در error path dummy queue فاقد `mark_terminal_failed` است؛ علاوه بر تست، وابستگی‌های پنهان Worker را نشان می‌دهد.

**اثر:** تا وقتی suite سبز نیست، نمی‌توان به refactorهای crawler و تغییرات کیفیت محتوا اطمینان کرد. این موضوع مسیر اصلی محصول، یعنی crawl و ذخیره‌سازی محتوا، را تحت تأثیر قرار می‌دهد.

**پیشنهاد:**

- تصمیم بگیرید شکست‌ها ناشی از تغییر رفتار مطلوب هستند یا regression.
- اگر `decision:v5` رفتار جدید است، تست‌ها و گزارش migration quality model به‌روز شوند.
- `RobotsResult.__bool__` یا تست‌ها اصلاح شوند؛ بهتر است کد مصرف‌کننده همیشه `.allowed` را بخواند.
- Worker dependency interface برای robots/queue formal شود تا dummy/fakeها با protocol سازگار باشند.
- newline preservation در extractor تعیین تکلیف شود: اگر برای NLP/indexing لازم است، regression است؛ اگر normalization عمدی است، تست تغییر کند.

#### C-CR-02: احتمال تأثیر مستقیم تغییر decision engine بر کیفیت داده

**شواهد:** یک مقاله borderline که قبلاً MEDIUM انتظار می‌رفت، اکنون LOW شده است.

**اثر:** کاهش حساسیت کیفیت می‌تواند باعث drop شدن اسناد قابل قبول فارسی، کم شدن coverage index و bias در داده شود.

**پیشنهاد:** dataset regression واقعی از صفحات فارسی/انگلیسی ساخته شود و آستانه‌های v5 با precision/recall گزارش شوند.

#### C-CR-03: robots result truthiness خطرناک است

**شواهد:** تست `assert not await handler.is_allowed(...)` شکست می‌خورد در حالی که `RobotsResult(allowed=False, ...)` برگشته است.

**اثر:** هر کد legacy که `if await is_allowed(url):` استفاده کند، ممکن است object truthy را allowed تلقی کند و robots.txt را نقض کند. این از نظر اخلاقی/حقوقی و reputation crawler بحرانی است.

**پیشنهاد:**

- `RobotsResult.__bool__` را به `return self.allowed` پیاده کنید یا نام API را از `is_allowed` به `check_allowed` تغییر دهید و تمام call siteها را enforce کنید.
- با `rg "is_allowed\("` همه مصرف‌کننده‌ها audit شوند.

### مشکلات مهم Crawler

#### C-MJ-01: وابستگی Worker به attributeهای غیررسمی robots/queue

**شواهد:** fakeهای تست XML به علت نبود `fail_mode` و `mark_terminal_failed` شکست می‌خورند.

**اثر:** coupling پنهان باعث می‌شود تغییرات queue/robots به سرعت تست‌ها و runtime را بشکنند.

**پیشنهاد:** Protocol/interface رسمی برای `RobotsHandlerLike` و `QueueManagerLike` تعریف شود.

#### C-MJ-02: Global process/thread pool در worker

**شواهد:** خود کد comment دارد که executor global «ایده‌آل نیست» و بهتر است در `main.py` ساخته و تزریق شود.

**اثر:** تست‌پذیری، shutdown تمیز، resource leak و رفتار چند worker دشوارتر می‌شود.

**پیشنهاد:** dependency injection برای executorها و lifecycle management در supervisor.

#### C-MJ-03: warnings deprecation و config test warning

**شواهد:** اجرای تست‌ها `PytestConfigWarning` برای گزینه ناشناخته `asyncio_default_fixture_loop_scope`، هشدارهای Tortoise `pk/index` و `uvloop.install()` deprecated نشان داد.

**اثر:** امروز blocker نیست، اما با upgrade Python/dependency ممکن است به شکست واقعی تبدیل شود.

**پیشنهاد:** pytest config و Tortoise field declarations و uvloop usage به‌روز شوند.

#### C-MJ-04: backpressure و scale thresholds نیاز به calibration عملیاتی دارند

**شواهد:** supervisor براساس lag و latency p95 scale می‌کند. thresholds از env می‌آیند.

**اثر:** بدون baseline load test، scale up/down ممکن است oscillation یا underutilization ایجاد کند.

**پیشنهاد:** load test و dashboard dedicated برای lag/latency/worker count/throughput.

### مشکلات اولویت پایین Crawler

- پیام‌ها و commentهای ترکیبی فارسی/انگلیسی در بعضی فایل‌ها بهتر است استاندارد شوند.
- فایل‌های گزارش/داشبورد Grafana داخل مسیر crawler monitoring typo `granfa` دارند.
- config defaults مانند `MAX_DOWNLOAD_BYTES=2MB` باید در README عملیاتی مستند شود.

---

## 4.3 سرویس Radar UI (`services/jooya_radar_ui`)

### وضعیت مثبت

- build تولیدی UI موفق است.
- OpenAPI types قبل از build تولید می‌شود.
- UI دارای صفحات Overview, Sources, SourceDetail, Discovery, Frontier, Scheduler, Stats, Health و auth flow است.
- access token در memory نگه داشته می‌شود، که از نگهداری access token در localStorage بهتر است.

### مشکلات بحرانی UI

#### UI-CR-01: refresh token در `localStorage`

**شواهد:** `src/api/auth.ts` refresh token را با کلید `jooya.refresh_token` در `window.localStorage` می‌نویسد/می‌خواند.

**اثر:** هر XSS در UI یا dependencyهای frontend می‌تواند refresh token بلندمدت را سرقت کند. چون refresh rotation فعال است، مهاجم با سرعت کافی می‌تواند session را تصاحب کند.

**پیشنهاد:**

- مهاجرت به HttpOnly Secure SameSite cookie برای refresh token.
- در صورت نیاز به SPA-only، استفاده از refresh token rotation همراه با reuse detection، CSP سخت‌گیرانه، dependency audit و کاهش TTL.
- حذف هرگونه rendering HTML ناامن و اضافه کردن security headers در nginx.

### مشکلات مهم UI

#### UI-MJ-01: نبود script تست استاندارد

**شواهد:** اجرای `npm test -- --run` با `Missing script: "test"` شکست خورد، در حالی که فایل `src/pages/sourcesSorting.test.ts` وجود دارد.

**اثر:** تست‌های UI در CI قابل اجرا نیستند یا حداقل discoverability ندارند.

**پیشنهاد:** اضافه کردن Vitest/Jest config و scriptهای `test`, `test:run`.

#### UI-MJ-02: bundle اصلی بزرگ‌تر از threshold است

**شواهد:** build هشدار داد chunk اصلی بعد از minification حدود `582.65 kB` است.

**اثر:** initial load کندتر، مخصوصاً برای شبکه‌های ضعیف؛ همچنین cache invalidation کل برنامه را تحت تأثیر قرار می‌دهد.

**پیشنهاد:** route-level lazy loading، manual chunks برای recharts/vendor، و budget در CI.

#### UI-MJ-03: contract copy duplication

**شواهد:** قرارداد OpenAPI هم در root `contracts/api/v1/openapi.json` و هم در `services/jooya_radar_ui/contracts/api/v1/openapi.json` وجود دارد.

**اثر:** اگر sync فراموش شود، UI types از contract قدیمی ساخته می‌شوند.

**پیشنهاد:** یک source of truth و check CI برای diff دو فایل.

### مشکلات اولویت پایین UI

- مدیریت خطا در login/refresh بیشتر raw text را نشان می‌دهد؛ UX خطاها می‌تواند با ErrorResponse schema همگام شود.
- localStorage برای locale قابل قبول است، اما باید namespace و fallback validation بهتر شود.
- screenshot regression برای صفحات اصلی وجود ندارد.

---

## 4.4 سرویس OpenSearch Indexer (`services/opensearch_indexer.py` و OpenSearch compose)

### وضعیت مثبت

- Indexer از bulk indexing، retry، DLQ، idempotency و metrics پشتیبانی می‌کند.
- تنظیمات env-driven دارد و تست مربوطه در Crawler suite وجود دارد.

### مشکلات بحرانی OpenSearch

#### OS-CR-01: security plugin در OpenSearch غیرفعال است

**شواهد:** compose مقدار `plugins.security.disabled: "true"` دارد.

**اثر:** اگر سرویس از localhost فراتر exposed شود یا در شبکه container ناامن باشد، data/index قابل خواندن و تغییر است.

**پیشنهاد:**

- فعال‌سازی security در محیط production.
- تعریف user/password/role برای indexer و read-only dashboards.
- TLS و network policy.

### مشکلات مهم OpenSearch/Indexer

#### OS-MJ-01: queue source پیش‌فرض `stdin-jsonl` است

**شواهد:** `IndexerConfig.queue_source` default برابر `stdin-jsonl` است.

**اثر:** این برای تست و batch مناسب است، اما برای production event stream کافی نیست مگر اینکه supervisor/pipe بیرونی وجود داشته باشد.

**پیشنهاد:** adapter واقعی برای Postgres frontier/outbox، Kafka/RabbitMQ یا queue منتخب پروژه اضافه شود.

#### OS-MJ-02: DLQ پیش‌فرض داخل `reports/` است

**شواهد:** `DEFAULT_DLQ_PATH = "reports/opensearch-indexer-dead-letter.jsonl"`.

**اثر:** reports برای گزارش‌های انسانی است، نه داده عملیاتی dead-letter. این می‌تواند repo/workdir را آلوده و retention را سخت کند.

**پیشنهاد:** مسیر DLQ runtime مثل `/var/lib/jooya/indexer/dlq/*.jsonl` یا object storage.

### مشکلات اولویت پایین OpenSearch/Indexer

- healthcheck فقط `curl /` است و index readiness یا auth را بررسی نمی‌کند.
- memory ثابت `-Xms4g -Xmx4g` برای همه محیط‌ها سنگین است.

---

## 4.5 Storage و Database Layer

### وضعیت مثبت

- PostgreSQL، MongoDB و OpenSearch هرکدام وظیفه مشخص دارند.
- گزارش‌های قبلی روی schema split، index audit، partial index compatibility، retention policy و migration compatibility کار کرده‌اند.
- Alembic برای Radar وجود دارد.

### مشکلات بحرانی Storage

#### ST-CR-01: secrets پایگاه داده در compose از env می‌آید اما policy اعتبارسنجی production دیده نمی‌شود

**اثر:** اگر `.env` ضعیف یا پیش‌فرض استفاده شود، postgres/mongo/openSearch قابل سوءاستفاده می‌شوند.

**پیشنهاد:** check اجباری برای production secrets، secret manager، و عدم استفاده از credential ساده.

### مشکلات مهم Storage

#### ST-MJ-01: MongoDB در compose بدون auth explicit دیده می‌شود

**اثر:** هرچند bind به localhost است، در شبکه backend containerها ممکن است بدون credential به Mongo وصل شوند. برای production auth و role لازم است.

#### ST-MJ-02: retention و purge باید job-oriented باشد

**اثر:** retention در Radar error events داخل request انجام می‌شود؛ برای frontier/stats نیز باید jobs قابل مشاهده با metric وجود داشته باشد.

#### ST-MJ-03: migrationها با application import coupling دارند

**شواهد:** migration auth از `radar.domain.services.auth_service import hash_password` استفاده می‌کند.

**اثر:** تغییر future در application code می‌تواند migration قدیمی را غیرقابل اجرا کند.

**پیشنهاد:** migrationها self-contained باشند یا seed data در command جداگانه انجام شود.

### مشکلات اولویت پایین Storage

- نیاز به schema drift check بین `core/configs/structure_only.sql` و migrationها.
- backup/restore runbook در root reports دیده نشد و باید اضافه شود.

---

## 4.6 Monitoring/Observability

### وضعیت مثبت

- Prometheus، Loki، Promtail و Grafana در compose وجود دارند.
- Radar trace id و error event logging دارد.
- Crawler metrics گسترده برای latency، backpressure، quality و XML دارد.

### مشکلات بحرانی Observability

#### OBS-CR-01: Grafana credential پیش‌فرض `admin/admin`

**اثر:** برای هر محیط غیرمحلی غیرقابل قبول است.

**پیشنهاد:** رمز از secret manager، اجبار تغییر رمز، و عدم commit/compose credential پیش‌فرض.

### مشکلات مهم Observability

#### OBS-MJ-01: Promtail به `/var/log` و Docker containers read-only mount شده است

**اثر:** از نظر visibility خوب است، اما در production باید privacy/sensitive log policy و label filtering دقیق داشته باشد.

#### OBS-MJ-02: alerting rules دیده نشد

**اثر:** monitoring بدون alerting فعال، بیشتر reactive است.

**پیشنهاد:** rules برای DB down، crawler lag، error rate، auth failures، indexer DLQ، OpenSearch health، disk pressure.

### مشکلات اولویت پایین Observability

- نام containerها fixed است و اجرای چند environment روی یک host را دشوار می‌کند.
- dashboard provisioning در compose کامل دیده نمی‌شود.

---

## 5) مشکلات کل سیستم با نگاه معماری

## 5.1 بحرانی

1. **Hardening production هنوز کامل نیست.** چند default ناامن شامل JWT secret، admin password، Grafana password و OpenSearch security disabled وجود دارد.
2. **Crawler که هسته ارزش محصول است، suite سبز ندارد.** حتی اگر برخی شکست‌ها به علت تست قدیمی باشند، تا زمانی که رفتار مطلوب مستند و تست‌ها هماهنگ نشوند، release risk بالاست.
3. **مرزهای trust بین سرویس‌ها کامل enforce نشده‌اند.** Mongo/OpenSearch/Grafana بیشتر local/dev-safe هستند تا production-safe.

## 5.2 مهم

1. **CI/CD quality gates نیازمند تکمیل است.** Radar تست دارد، UI test script ندارد، Crawler failing است، contract sync باید gate شود.
2. **Production scale نیاز به backendهای مشترک دارد.** rate limiting، session/security state و queue/indexing باید multi-replica-aware باشند.
3. **Operational runbook ناقص است.** backup/restore، incident response، secret rotation، reindex، DLQ replay و crawler politeness tuning باید مستند شوند.
4. **گزارش‌ها و source of truthها پراکنده‌اند.** root reports استاندارد اصلی است ولی گزارش‌های داخلی سرویس و contract copies وجود دارند.

## 5.3 اولویت پایین

1. بدهی naming/typo و یکدست‌سازی اصطلاحات.
2. کاهش warningها قبل از upgrade dependencyها.
3. بهبود UX خطاها و loading states در UI.

---

## 6) مشکلاتی که در گزارش‌های قبلی صریح نبودند یا اکنون دوباره تأیید شدند

1. **`JWT_SECRET_KEY=change-me` به عنوان default خطرناک** و عدم تزریق آن در compose.
2. **Grafana `admin/admin`** در compose.
3. **OpenSearch security disabled** در compose.
4. **MongoDB بدون auth explicit** در compose.
5. **نبود `npm test` در UI** با وجود فایل test.
6. **شکست فعلی suite کامل Crawler** با جزئیات 7 failure.
7. **خطر truthiness در `RobotsResult`** که می‌تواند robots disallow را در call siteهای legacy دور بزند.
8. **DLQ پیش‌فرض indexer داخل `reports/`** که با کاربری گزارش‌های انسانی تداخل دارد.
9. **migrationهای Alembic وابسته به application import** برای hash کردن password seed.
10. **عدم تزریق CORS env به Radar در compose** در حالی که config انتظار آن را دارد.

---

## 7) برنامه پیشنهادی رفع بر اساس اولویت

### فاز 0 - توقف ریسک‌های امنیتی فوری

1. fail-fast برای `JWT_SECRET_KEY` ناامن در production.
2. حذف/جایگزینی seed رمز `1234` با bootstrap secret.
3. تغییر Grafana password و OpenSearch security برای production profile.
4. مستندسازی `.env.example` امن و check `core/checks/check_radar_env_alignment.py` برای secret/CORS.

### فاز 1 - سبز کردن کیفیت اصلی

1. رفع یا به‌روزرسانی 7 شکست Crawler.
2. اضافه کردن `npm test` و اجرای حداقل Vitest برای UI.
3. اضافه کردن CI gate برای:
   - Radar pytest
   - Crawler pytest
   - UI build + tests
   - OpenAPI contract sync

### فاز 2 - production scalability

1. Redis-backed rate limiter.
2. انتقال purgeهای retention به maintenance jobs.
3. queue واقعی برای OpenSearch indexer و DLQ خارج از reports.
4. alerting rules برای مسیرهای حیاتی.

### فاز 3 - hardening و نگهداشت

1. cookie-based refresh token یا BFF session برای UI.
2. code splitting UI.
3. cleanup deprecation warnings.
4. گزارش index واحد برای تمام reports و migration گزارش‌های سرویس به root reports در صورت نیاز.

---

## 8) نتیجه نهایی

سامانه Jooya از نظر معماری، تفکیک سرویس‌ها و تلاش‌های قبلی برای contract، auth، observability و storage maturity مسیر درستی دارد. Radar API در وضعیت تستی مناسبی است و UI build می‌شود. با این حال، برای ادعای آمادگی production سه مانع اصلی وجود دارد:

1. **ناامن بودن چند default و wiring عملیاتی**؛ مخصوصاً JWT secret، admin credentials، Grafana و OpenSearch.
2. **سبز نبودن Crawler suite**؛ که برای محصول crawler-centric ریسک مستقیم کیفیت داده و رفتار runtime است.
3. **کامل نبودن quality gates و multi-replica operational design**؛ مخصوصاً rate limiting، UI tests، contract sync، queue/indexer wiring و alerting.

تا رفع موارد بحرانی، پیشنهاد می‌شود deployment فقط در محیط توسعه/آزمایشی و پشت شبکه محدود انجام شود، نه production عمومی.

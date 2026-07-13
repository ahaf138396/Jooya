# گزارش جامع بررسی سیستم Jooya: نوآوری، بلوغ پروژه، بلوغ مهندسی و هوشمندی

## 1. خلاصه مدیریتی

این گزارش بر اساس مرور مستقیم کد، قراردادهای داده، مستندات، تست‌ها، تنظیمات Docker/Monitoring و مسیرهای اجرایی سرویس‌های **JooyaCrawler**، **Jooya Radar**، **Radar UI** و **OpenSearch Indexer** تهیه شده است. سطح بلوغ کلی پروژه را می‌توان «میانی رو به پیشرفته» ارزیابی کرد: سیستم از معماری چندسرویسی، قرارداد مالکیت داده، صف پایدار، پردازش ناهمگام، observability، احراز هویت، تست‌های گسترده و چندین مسیر هوشمند استخراج/رتبه‌بندی محتوا استفاده می‌کند؛ اما در حوزه مدل‌های NLP/NN هنوز بیشتر در مرحله inference قابل‌پیکربندی و hybrid heuristic/ML است و شواهد کافی از pipeline آموزش، model registry، ارزیابی آفلاین مدل و versioning رسمی مدل‌ها در مخزن دیده نشد.

## 2. دامنه بررسی و روش‌شناسی

### 2.1 اجزای بررسی‌شده

- `services/JooyaCrawler`: سرویس crawler، parser، worker، storage، quality/decision، robots، queue manager و metrics.
- `services/jooya_radar`: API مدیریتی Radar، scheduler، discovery، auth، stats، migrationها و workerهای پس‌زمینه.
- `services/jooya_radar_ui`: رابط React/Vite برای مشاهده و مدیریت منابع، صف، سلامت و آمار.
- `services/opensearch_indexer.py`: سرویس ایندکس‌گذاری batch/retry/dead-letter برای OpenSearch.
- `data_contract.md`: مرزبندی مالکیت داده بین Radar و Crawler.
- `core/docker-compose.yml` و monitoring configها: اجرای ترکیبی Postgres/Mongo/OpenSearch/Prometheus/Loki/Grafana/Promtail.
- تست‌های Python و TypeScript موجود در مسیرهای `tests` و `test`.

### 2.2 روش بررسی

- بررسی ساختار فایل‌ها و مستندات اصلی.
- جست‌وجوی هدفمند برای مفاهیم ML/NLP/NN، quality، language، duplicate، scheduler، auth، queue، metrics و OpenSearch.
- خواندن مسیرهای runtime اصلی: startup crawler، worker processing، HTML extraction، rankerها، decision engine، Radar app و scheduler.
- اجرای تست‌های منتخب برای سنجش وضعیت پایه مهندسی و صحت بخش‌های حساس.

## 3. معماری کلان سیستم

### 3.1 تفکیک مسئولیت‌ها

سیستم به‌صورت چندسرویسی طراحی شده است:

1. **Radar**: مالک lifecycle منابع، scheduling، discovery، recrawl و API مدیریتی.
2. **Crawler**: مصرف‌کننده تسک‌های زمان‌بندی‌شده، fetch، parse، کیفیت‌سنجی، deduplication و ذخیره خروجی اجرایی.
3. **MongoDB**: نگهداری HTML خام، parsed text و متادیتاهای سندی/تحلیلی.
4. **PostgreSQL**: نگهداری frontier، metadata ساخت‌یافته، تصمیم‌ها، کاربران، refresh tokenها، robots cache و آمار.
5. **OpenSearch Indexer**: مسیر جداگانه برای ایندکس‌گذاری اسناد با retry و dead-letter.
6. **Radar UI**: لایه مدیریت/مشاهده برای منابع، health، scheduler، frontier و stats.

### 3.2 قرارداد مالکیت داده

وجود سند `data_contract.md` یک نشانه مهم بلوغ معماری است. طبق قرارداد، Radar مالک canonical queue در `urls_frontier` است و مجاز به برنامه‌ریزی crawl و تنظیم metadata صف است؛ Crawler فقط مصرف و outcome اجرایی را گزارش می‌کند. این تفکیک از ایجاد race condition و write conflict بین سرویس‌ها جلوگیری می‌کند.

### 3.3 الگوی runtime crawler

Crawler با AsyncIO اجرا می‌شود، queue را warmup می‌کند، metrics server را بالا می‌آورد، Mongo را وصل می‌کند، schema preflight انجام می‌دهد و سپس worker pool را فعال می‌کند. حالت startup strict/degraded نیز وجود دارد؛ در حالت degraded، سرویس بدون worker منتظر آماده‌شدن schema می‌ماند و با retry بعدی workers را فعال می‌کند.

## 4. نوآوری‌های موجود

### 4.1 استخراج محتوای hybrid: heuristic + ML-assisted

مهم‌ترین نوآوری سیستم، استخراج محتوای اصلی صفحه با ترکیب امتیازدهی heuristic و ML است. `PageProcessor` برای block ranking از تنظیمات `USE_ML_BLOCK_RANKER`، `ML_MODEL_PATH`، backend inference، device preference و CUDA استفاده می‌کند. سپس وزن‌های heuristic و ML را با ensemble ترکیب می‌کند. این طراحی باعث می‌شود سیستم در نبود مدل نیز با fallback rule-based کار کند و در صورت وجود مدل از inference استفاده کند.

### 4.2 backends چندگانه inference

`BlockRanker` از چند backend پشتیبانی می‌کند:

- `logistic_json`: مدل سبک logistic regression از JSON.
- `torch`: مدل TorchScript/PyTorch.
- `onnx`: مدل ONNX Runtime.
- `heuristic`: fallback بدون ML.

این abstraction از نظر product engineering ارزشمند است؛ زیرا امکان deployment مدل‌های سبک و سنگین را بدون تغییر orchestration parser فراهم می‌کند.

### 4.3 مسیر آماده برای Neural Network

در انتهای `block_ranker.py` یادداشتی وجود دارد که سطح inference کوچک و قابل‌تعویض نگه داشته شده تا در فاز بعدی mini-transformer encoder با classification head جایگزین یا اضافه شود. بنابراین NN به‌صورت production-ready train/eval pipeline در مخزن دیده نمی‌شود، اما طراحی کد برای ورود NN آماده شده است.

### 4.4 sentence-level noise filtering

سیستم علاوه بر block-level extraction، sentence-level ranker هم دارد. `SentenceRanker` یک LogisticSentenceModel را از JSON بارگذاری می‌کند و برای هر جمله احتمال noise را برآورد می‌کند. در صورت نبود مدل، fallback rule-based فعال می‌شود.

### 4.5 language purity و NLP سبک فارسی

سیستم برای زبان فارسی چند سیگنال محاسبه می‌کند:

- نسبت کاراکترهای فارسی.
- purity توکن‌ها بر اساس غلبه اسکریپت فارسی در هر token.
- script consistency.
- language confidence وزنی.

این بخش NLP آماری/قاعده‌محور محسوب می‌شود، نه مدل زبانی عمیق. استفاده از regexهای فارسی، normalization عربی/فارسی (`ي/ك` به `ی/ک`) و sentence splitting فارسی نشان می‌دهد سیستم برای محتوای فارسی بهینه‌سازی شده است.

### 4.6 deduplication دقیق و نزدیک

برای duplicate detection دو لایه وجود دارد:

- exact duplicate با SHA-256 روی canonicalized text.
- near duplicate با SimHash 64-bit روی shingles و مقایسه Hamming similarity.

این قابلیت برای crawler خبری/محتوایی بسیار کاربردی است و جلوی index کردن نسخه‌های تکراری را می‌گیرد.

### 4.7 domain-aware boilerplate learning

Worker پس از استخراج، fingerprintهای blockها را در Mongo ذخیره می‌کند و در crawlهای بعدی از frequent fingerprints دامنه برای context parser استفاده می‌کند. این مکانیسم نوعی یادگیری سبک دامنه‌ای/حافظه عملیاتی است که بدون training رسمی مدل، boilerplateهای پرتکرار را شناسایی می‌کند.

### 4.8 decision engine چندسیگناله

`decision_engine.py` کیفیت محتوا را با word count، longest block، link density، unique word ratio، Persian ratio، repetition penalty، list-heavy بودن، meta description، page kind، extraction confidence، spam diagnostics و language gate محاسبه می‌کند. این موتور تصمیم‌گیری deterministic و قابل توضیح است.

### 4.9 adaptive worker pool و backpressure

Crawler هم در سطح pool و هم در سطح worker adaptive است:

- supervisor بر اساس lag صف و p95 latency workerها scale up/down انجام می‌دهد.
- هر worker با rolling p95/p99 target concurrency خود را تنظیم می‌کند.
- backpressure سه سطح soft/hard/failsafe بر اساس lag صف دارد.

### 4.10 startup degraded mode

امکان شروع سرویس در حالت degraded بدون worker تا زمان آماده‌شدن schema، نوآوری عملیاتی مناسبی است و deployهای multi-service را تحمل‌پذیرتر می‌کند.

### 4.11 observability غنی

Prometheus metrics برای queue، startup، schema readiness، degraded duration، backpressure، p95 latency، extraction ratios، ML attempts/fallbacks، duplicate، indexability، useful documents و language confidence وجود دارد. این سطح observability برای سیستم crawler بالاتر از متوسط است.

### 4.12 امنیت API و hygiene خطا

Radar از default authentication dependency، JWT settings، refresh token rotation، password hashing با PBKDF2، rate limiting، trace id، structured error response و sanitization خطاها قبل از ذخیره استفاده می‌کند.

### 4.13 OpenSearch Indexer مستقل و idempotent

Indexer به‌صورت سرویس مستقل با batch، retry، backoff، DLQ و metrics طراحی شده است. Queue contract آن به‌صورت Protocol تعریف شده و در نتیجه adapterهای Kafka/SQS/Redis Stream می‌توانند بدون تغییر core اضافه شوند.

## 5. وضعیت NLP، ML، NN و هوشمندی

### 5.1 جمع‌بندی سریع

| حوزه | وضعیت موجود | بلوغ | توضیح |
|---|---|---:|---|
| NLP قاعده‌محور فارسی | موجود | خوب | regex فارسی، char/script ratio، token purity، sentence splitting، normalization کلمات |
| Feature engineering محتوایی | موجود | خوب | text/html ratio، unique ratio، repetition، link density، longest block، list stats |
| ML سبک | موجود | متوسط رو به خوب | logistic JSON برای block/sentence، backend قابل‌تعویض |
| NN/Deep Learning | آماده‌سازی شده ولی شواهد مدل فعال محدود است | اولیه | Torch/ONNX inference هست، اما train/eval/model registry دیده نشد |
| Dedup intelligence | موجود | خوب | canonical hash + simhash near duplicate |
| Decision intelligence | موجود | خوب | deterministic explainable scoring با spam/language/extraction gates |
| Online learning | محدود/ضمنی | متوسط | domain block fingerprints نوعی حافظه دامنه‌ای است، نه یادگیری مدل |

### 5.2 NLP در کجا استفاده شده است؟

1. **HTML extraction**: حذف noise، تشخیص خطوط junk، split جمله فارسی، regexهای فارسی و انگلیسی برای noisy sentenceها.
2. **Quality adapter**: محاسبه language signals از متن استخراج‌شده.
3. **Content features**: شمارش کلمات، نسبت unique word، repetition و longest block.
4. **Decision engine**: استفاده از Persian ratio و language confidence برای downgrade/skip indexing.
5. **Metadata storage**: ذخیره language confidence، token purity و script consistency در metadata analytics.

### 5.3 ML در کجا استفاده شده است؟

1. **BlockRanker**: احتمال main content بودن block با logistic JSON، Torch یا ONNX.
2. **SentenceRanker**: احتمال noise بودن sentence با logistic JSON.
3. **Extraction ensemble**: ترکیب امتیاز heuristic و ML با وزن‌های قابل تنظیم.
4. **Metrics**: شمارش ML attempts و fallbackها برای block/sentence.
5. **Runtime config**: `USE_ML_BLOCK_RANKER`، `ML_MODEL_PATH`، `INFERENCE_BACKEND`، `DEVICE_PREFERENCE`، `ENABLE_CUDA`، `SENTENCE_ML_MODEL_PATH` و thresholdها.

### 5.4 NN در کجا استفاده شده است؟

در کد، backendهای Torch و ONNX وجود دارند؛ بنابراین اجرای مدل NN در production از نظر فنی ممکن است. اما در مخزن شواهد زیر دیده نشد:

- فایل مدل `.pt`/`.onnx` version شده.
- pipeline آموزش یا fine-tuning.
- dataset annotation یا evaluation report مدل.
- model registry یا model card.

پس وضعیت NN را باید «زیرساخت inference آماده، بهره‌برداری مدل عمیق نامشهود/اثبات‌نشده در repo» دانست.

## 6. بلوغ پروژه

### 6.1 نقاط قوت بلوغ محصول/پروژه

- معماری چندسرویسی با تقسیم مسئولیت روشن.
- قرارداد داده explicit بین Radar و Crawler.
- مستندات متعدد در `reports` و READMEها.
- API contract در OpenAPI و کپی contract برای UI.
- مهاجرت‌های Alembic برای Radar.
- تست‌های زیاد برای crawler، radar و UI contract/sorting.
- قابلیت مانیتورینگ و dashboard.
- مسیر امنیتی نسبتاً کامل برای auth/password/JWT/rate limiting.
- graceful/degraded startup و resilience عملیاتی.

### 6.2 نقاط ضعف بلوغ پروژه

- نسخه پروژه در Radar هنوز `0.1.0` است؛ این می‌تواند نشان دهد maturity محصول رسمی هنوز early-stage است.
- گزارش‌ها فراوان‌اند اما احتمال پراکندگی knowledge زیاد است؛ یک index/master architecture document به‌روز نیاز است.
- contract بین UI و backend وجود دارد، اما automation کامل generate/validate در CI از شواهد repo قطعی نیست.
- مدل ML/NN مستندات model lifecycle ندارد.
- OpenSearch indexer queue adapter فعلی production-safe برای JSONL/stdin است، اما adapterهای high-throughput واقعی در repo دیده نشدند.

### 6.3 امتیاز پیشنهادی بلوغ پروژه

- **بلوغ معماری:** 8/10
- **بلوغ محصول اجرایی:** 6.5/10
- **بلوغ داده/قرارداد:** 7.5/10
- **بلوغ مستندات:** 7/10
- **بلوغ ML/AI productization:** 4.5/10

## 7. بلوغ مهندسی

### 7.1 Async و performance

Crawler از AsyncIO، httpx AsyncClient، process pool برای parsing CPU-bound، thread pool/semaphore برای GPU inference، uvloop optional و backpressure استفاده می‌کند. این‌ها نشان‌دهنده آگاهی خوب از bottleneckهای crawler هستند.

### 7.2 reliability و fault tolerance

- retry اتصال queue با exponential backoff.
- degraded mode برای schema readiness.
- reschedule taskها با max failure و terminal failure.
- fallback برای missing DB column در outbound_links.
- robots fail-open/fail-closed metrics.
- skip برای large bodies و unsupported content.
- graceful shutdown process pool و worker tasks.

### 7.3 testing

وجود تست‌های متعدد برای parser، content quality، worker، scheduler، auth، CORS، schema contract، robots، OpenSearch indexer و UI sorting نشانه مهندسی قابل قبول است. اجرای تست‌های منتخب در این بررسی موفق بود.

### 7.4 observability

Metrics بسیار گسترده‌اند و از high-cardinality labelها تا حدی پرهیز شده است؛ حتی در `data_contract.md` تاکید شده correlation_id نباید metric label شود. این نکته از بلوغ عملیاتی خبر می‌دهد.

### 7.5 امنیت

Radar دارای auth default dependency، exempt paths، JWT refresh rotation config، PBKDF2 password hashing، rate limiting، sanitization و trace id است. نقطه ضعف مهم: default `jwt_secret_key` برابر `change-me` است و باید در production enforced شود که مقدار امن تنظیم شده باشد.

### 7.6 امتیاز پیشنهادی بلوغ مهندسی

- **Backend engineering:** 8/10
- **Crawler engineering:** 8.5/10
- **Operational resilience:** 8/10
- **Security engineering:** 7/10
- **Frontend engineering:** 6.5/10
- **Testing maturity:** 7.5/10

## 8. تحلیل سرویس‌ها

### 8.1 JooyaCrawler

Crawler قوی‌ترین و هوشمندترین بخش سیستم است. قابلیت‌های کلیدی:

- fetch با محدودیت اندازه body.
- تشخیص HTML/XML/feed/sitemap.
- پردازش sitemap index و urlset.
- robots.txt policy.
- domain crawl policy و delay.
- extraction با BeautifulSoup + heuristic + ML-assisted ranker.
- quality features و decision engine.
- exact/near dedup.
- ذخیره raw/parsed در Mongo.
- ذخیره metadata/analytics/decision در Postgres.
- enqueue لینک‌های معتبر جدید.
- adaptive throttle و metrics.

### 8.2 Jooya Radar

Radar نقش control plane را دارد:

- مدیریت sourceها.
- scheduler برای seed و recrawl.
- discovery refresh از sitemap/html.
- API health/stats/scheduler/sources/auth.
- auth و rate limiting.
- error event retention.
- migrations برای refresh tokens، users، frontier indexes و metadata split.

### 8.3 Radar UI

UI با React/Vite/TypeScript پیاده شده و صفحه‌هایی برای Overview، Sources، Source Detail، Scheduler، Frontier، Health، Stats، Discovery و URL Inspector دارد. نقاط قوت: type generated contract و تست sorting. نقطه ضعف: نسبت به backend evidence کمتر از maturity پیشرفته دارد.

### 8.4 OpenSearch Indexer

Indexer از نظر طراحی production-conscious است: batch، retry، transient status codes، backoff، dead-letter و metrics. اما adapter اصلی فعلی JSONL/stdin است و برای throughput بالا باید adapter عملیاتی واقعی اضافه شود.

## 9. ریسک‌ها و بدهی‌های فنی

### 9.1 ریسک‌های ML/NN

- نبود model artifactهای versioned.
- نبود train/eval scripts.
- نبود dataset و معیارهای precision/recall برای block/sentence ranker.
- fallback زیاد ممکن است در production بدون alert جدی کیفیت را کاهش دهد.
- CUDA/Torch/ONNX pathها وجود دارند، اما operational validation آن‌ها مشخص نیست.

### 9.2 ریسک‌های امنیتی

- مقدار پیش‌فرض `JWT_SECRET_KEY=change-me` باید در production hard fail شود.
- rate limiter حافظه‌ای است و خود کد TODO دارد که باید با Redis/shared backend جایگزین شود.
- auth exempt paths باید در deployment audit شوند.

### 9.3 ریسک‌های عملیاتی

- Mongo و Postgres هر دو sourceهای مهم metadata هستند؛ consistency و recovery playbook باید مستندتر شود.
- OpenSearch indexer DLQ پیش‌فرض داخل reports است؛ برای production بهتر است storage پایدار/قابل مانیتورینگ جداگانه باشد.
- schema ownership بین Crawler و Radar خوب تعریف شده، اما enforce خودکار contract violations هنوز دیده نشد.

### 9.4 ریسک‌های مستندسازی

- گزارش‌ها زیاد و پراکنده‌اند؛ نیاز به `reports/README.md` یا Architecture Decision Record index وجود دارد.
- مستندات ML/NLP باید از سطح کد به سند product/operation ارتقا یابد.

## 10. پیشنهادهای تکمیلی

### 10.1 مستندات پیشنهادی فوری

1. **ArchitectureOverviewReport**: نقشه سرویس‌ها، data flow، storage ownership و deployment topology.
2. **MLNlpModelLifecycleReport**: مدل‌ها، featureها، thresholdها، fallback، dataset، train/eval، metricهای کیفیت.
3. **OperationalRunbookReport**: startup modes، schema readiness، queue lag، backpressure، robots policies، DLQ handling.
4. **SecurityHardeningReport**: JWT secret enforcement، Redis rate limiter، CORS/auth exempt review، secret management.
5. **DataConsistencyReport**: consistency بین Mongo/Postgres/OpenSearch و recovery strategy.
6. **TestingCoverageReport**: ماتریس تست‌ها، شکاف‌های integration/e2e/load/security/ML evaluation.

### 10.2 اقدامات مهندسی پیشنهادی

- اضافه کردن hard fail برای `JWT_SECRET_KEY=change-me` در non-dev env.
- ساخت `models/` یا artifact registry policy، نه الزاماً commit مدل‌ها، بلکه model manifest/version card.
- افزودن benchmark parser/ML inference و گزارش latency p50/p95/p99.
- افزودن integration test برای مسیر کامل: Radar schedule → Crawler consume → Mongo/Postgres persist → Indexer ingest.
- افزودن alert rules برای ML fallback rate، language confidence افت‌کرده، duplicate ratio بالا و indexability پایین.
- افزودن Redis-backed distributed rate limiter.
- افزودن CI job برای contract drift بین `contracts/api/v1/openapi.json` و UI generated types.

## 11. نتیجه‌گیری

Jooya یک سیستم crawler/search intelligence با پایه مهندسی جدی است. بخش crawler از نظر extraction، quality scoring، deduplication، observability و backpressure بلوغ بالایی دارد. Radar به‌عنوان control plane نیز مرزبندی داده، scheduling و security مناسبی ارائه می‌کند. هوشمندی سیستم بیشتر از نوع **hybrid rules + lightweight ML + NLP آماری فارسی + operational intelligence** است. استفاده از NN از نظر interface و backend آماده شده، اما در repo به‌عنوان capability اثبات‌شده و مستندشده کامل دیده نمی‌شود. برای رسیدن به بلوغ بالاتر، تمرکز اصلی باید روی lifecycle رسمی مدل‌ها، مستندات معماری یکپارچه، تست end-to-end، hardening امنیتی production و adapterهای production-grade برای indexing/queue باشد.

## 12. پیوست: شواهد کلیدی کدی

- `data_contract.md`: مالکیت queue و مرز write بین Radar و Crawler.
- `services/JooyaCrawler/crawler/parsing/block_ranker.py`: backendهای logistic/Torch/ONNX و fallback heuristic.
- `services/JooyaCrawler/crawler/parsing/sentence_ranker.py`: مدل logistic sentence-level noise scoring.
- `services/JooyaCrawler/crawler/parsing/html_extractor.py`: orchestration استخراج hybrid، تنظیم ML، threshold و ensemble.
- `services/JooyaCrawler/crawler/parsing/quality_adapter.py`: language signals، quality confidence و ML fallback rate.
- `services/JooyaCrawler/crawler/parsing/near_dedup.py`: canonical hash و SimHash.
- `services/JooyaCrawler/crawler/decisions/decision_engine.py`: scoring، spam gate، language gate و skip indexing.
- `services/JooyaCrawler/crawler/worker.py`: pipeline کامل fetch/parse/quality/dedup/persist/enqueue و adaptive throttle.
- `services/JooyaCrawler/crawler/main.py`: startup strict/degraded، supervisor، worker scaling و metrics.
- `services/JooyaCrawler/crawler/monitoring/metrics_server.py`: metrics عملیاتی و quality/ML.
- `services/jooya_radar/radar/main.py`: FastAPI، auth dependency، rate limiting، trace id و error handling.
- `services/jooya_radar/radar/domain/services/scheduler_service.py`: scheduling seeds، recrawl، discovery refresh و force recrawl.
- `services/jooya_radar/radar/domain/services/auth_service.py`: PBKDF2 password hashing و migration از SHA256.
- `services/opensearch_indexer.py`: OpenSearch batch/retry/DLQ/metrics.

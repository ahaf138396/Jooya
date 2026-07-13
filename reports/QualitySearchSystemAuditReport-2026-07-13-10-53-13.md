# گزارش جامع ممیزی سیستم Jooya و ارزیابی کیفیت نهایی نتایج جستجو

## ۱) مشخصات گزارش

- **JobName:** `QualitySearchSystemAudit`
- **تاریخ/زمان تولید:** `2026-07-13` UTC
- **دامنه بررسی:** معماری کلی برنامه، قرارداد داده Radar ↔ Crawler، crawler، استخراج محتوا، ارزیابی کیفیت، تصمیم‌گیری برای index، OpenSearch indexer، UI/monitoring، تست‌ها و ریسک‌های کیفیت جستجو.
- **سؤال اصلی:** آیا ترکیب تمام این اجزا، در نهایت داده‌ای تولید می‌کند که وقتی کاربر جستجو می‌کند، نتایج واقعاً باکیفیت باشند؟

## ۲) خلاصه مدیریتی

پاسخ کوتاه: **سیستم فعلی از نظر pipeline جمع‌آوری، پاک‌سازی اولیه، امتیازدهی کیفیت، حذف نسبی spam/boilerplate، جلوگیری از duplicate، و آماده‌سازی برای ایندکس، پایه‌ی قابل‌قبولی برای تولید داده‌ی نسبتاً باکیفیت دارد؛ اما هنوز برای تضمین «نتایج جستجوی واقعاً باکیفیت» کامل نیست.**

دلیل این جمع‌بندی این است که کیفیت نتیجه جستجو فقط به کیفیت crawl و extraction وابسته نیست. برای کیفیت واقعی SERP باید چند حلقه دیگر هم کامل باشند: ranker جستجو، relevance scoring، تحلیل query intent، freshness، authority/source reputation، ارزیابی انسانی/آفلاین، telemetry جستجو، و بازخورد کاربر. در repository فعلی بخش‌های مربوط به **تولید سند کاندیدای نسبتاً پاک و قابل ایندکس** قوی‌تر از بخش‌های مربوط به **رتبه‌بندی نهایی و تجربه جستجوی کاربر** هستند.

بنابراین وضعیت را این‌گونه درجه‌بندی می‌کنم:

| محور | وضعیت | ارزیابی |
| --- | --- | --- |
| کشف URL و زمان‌بندی crawl | خوب | Radar مالک canonical frontier است و بودجه/recrawl دارد. |
| اجرای crawl | خوب | async worker، محدودیت حجم دانلود، robots، error handling و metrics وجود دارد. |
| استخراج متن اصلی | متوسط رو به خوب | rule-based + امکان ML block/sentence ranker، حذف noise، canonical/link extraction. |
| تشخیص کیفیت محتوا | متوسط رو به خوب | content score، spam flags، language confidence، extraction confidence و skip_indexing وجود دارد. |
| deduplication | خوب برای سطح crawler | exact/near duplicate signal در worker وجود دارد. |
| indexing | متوسط | OpenSearch indexer با retry/DLQ/idempotency هست، اما queue adapter پیش‌فرض بیشتر replay/stdin است. |
| رتبه‌بندی جستجو | نامشخص/ناکافی در شواهد فعلی | شواهد کافی از search API، ranker و relevance evaluation دیده نشد. |
| تست‌ها | خوب برای crawler | ۱۵۶ تست crawler پاس شدند؛ اما warningها و نبود test script در UI وجود دارد. |
| readiness عملیاتی | متوسط | observability وجود دارد، ولی check هم‌راستایی env Radar شکست خورد. |

## ۳) معماری کلی برنامه

### ۳.۱ اجزای اصلی

1. **JooyaCrawler**: هسته‌ی crawl و extraction. بر اساس README، وظایف آن شامل queue management، ذخیره HTML خام در MongoDB، workerهای موازی، scheduler، parser و pipeline استخراج لینک است.
2. **Jooya Radar**: سرویس FastAPI برای مدیریت sourceها، frontier، scheduler، robots و stats. Radar در طراحی جدید مالک canonical queue است.
3. **OpenSearch Indexer**: سرویس ingestion برای ارسال اسناد crawler به OpenSearch با batch، retry، DLQ و metric.
4. **Radar UI**: dashboard مدیریتی برای sourceها، health، frontier، scheduler و stats؛ نه موتور جستجوی کاربر نهایی.
5. **Monitoring stack**: Prometheus/Loki/Promtail configuration برای مشاهده وضعیت عملیاتی.

### ۳.۲ قرارداد مالکیت داده

قرارداد `data_contract.md` بسیار مهم است، چون از دوگانگی مالکیت queue جلوگیری می‌کند:

- Radar مالک canonical queue در `urls_frontier` است.
- Radar مسئول scheduling، source lifecycle، priority، task_kind و metadataهای برنامه‌ریزی است.
- Crawler فقط itemهای زمان‌بندی‌شده را مصرف می‌کند و outcome اجرا، محتوای استخراج‌شده و metadata runtime را می‌نویسد.

این قرارداد برای کیفیت داده مهم است، چون اگر crawler و Radar هر دو آزادانه frontier را تغییر دهند، duplicate crawl، race condition، stale state و آلودگی index رخ می‌دهد. وجود این قرارداد یک نقطه قوت معماری است.

## ۴) تحلیل مسیر داده از discovery تا index

### ۴.۱ Discovery و scheduling

Radar از `SchedulerService` برای seed، recrawl و discovery refresh استفاده می‌کند. نکات مثبت:

- محدودیت `max_global_per_run` و `max_frontier_per_source` مانع انفجار frontier می‌شود.
- seedها و recrawlها با `scheduled_for` و `correlation_id` ثبت می‌شوند.
- recrawl بر اساس سیاست `default_recrawl_seconds` انجام می‌شود.
- force recrawl status/errorها را reset می‌کند.

ریسک‌ها:

- کیفیت sourceها و seedها در نهایت تعیین‌کننده است. اگر sourceهای کم‌کیفیت یا spam وارد شوند، downstream فقط بخشی از آسیب را کم می‌کند.
- در گزارش فعلی شواهدی از source reputation، authority scoring، یا whitelist/blacklist هوشمند سطح دامنه به‌عنوان عامل ranking نهایی مشاهده نشد.

### ۴.۲ Claim و اجرای crawl

Crawler از `RadarQueueManager` برای اتصال به frontier استفاده می‌کند. نکات مثبت:

- schema preflight دارد و نبود table/enumهای حیاتی را fail-fast می‌کند.
- pool size از env قابل تنظیم است.
- `MAX_DEPTH` و `MAX_PAGES` برای کنترل crawl وجود دارد.
- task kindهای page/sitemap پشتیبانی می‌شوند.

نکته مهم عملیاتی: check هم‌راستایی env Radar در این اجرا شکست خورد؛ بنابراین هرچند کد preflight خوب است، پیکربندی compose/config هنوز نیاز به اصلاح دارد.

### ۴.۳ Fetch و محدودیت منابع

در worker:

- دانلود async با `httpx` انجام می‌شود.
- `MAX_DOWNLOAD_BYTES` و `MAX_DOWNLOAD_MB` برای جلوگیری از دانلود بدنه‌های خیلی بزرگ وجود دارد.
- document kind برای HTML/XML/feed/sitemap تفکیک می‌شود.
- metrics برای latency، skipped، duplicate، language، extraction و backpressure وجود دارد.
- robots handling و fail-open/fail-closed metrics دیده می‌شود.

این‌ها برای کیفیت نهایی مهم‌اند، چون crawl کنترل‌نشده باعث ورود فایل‌های نامرتبط، binary، feed noise و صفحات کم‌ارزش به index می‌شود.

### ۴.۴ Parsing و استخراج متن اصلی

`html_extractor.py` از چند لایه برای پاک‌سازی و استخراج استفاده می‌کند:

- حذف noise tagها مثل script/style/nav/footer/header/aside/form/iframe/svg.
- استخراج title، canonical، meta description و links.
- pruning محتوای hidden و boilerplate.
- scoring بلاک‌های candidate (`article`, `main`, `section`, `div`).
- link-heavy filtering.
- block ranker با امکان ML و fallback heuristic.
- sentence ranker با امکان ML.
- ensemble score بین heuristic و ML.
- domain repeated fingerprint برای حذف boilerplate تکراری.

این طراحی نسبت به parser ساده‌ی BeautifulSoup بسیار بهتر است و احتمال تولید متن تمیزتر را بالا می‌برد. با این حال، ضعف بالقوه این است که بدون مدل ML آموزش‌دیده و ارزیابی روی corpus فارسی واقعی، ruleها ممکن است برای قالب‌های متنوع سایت‌های فارسی خطا کنند: حذف اشتباه متن اصلی، نگه‌داشتن تبلیغ/related، یا بریدن متن مقاله.

### ۴.۵ Feature extraction و quality decision

`quality_adapter.py` و `decision_engine.py` هسته‌ی ارزیابی کیفیت هستند. سیگنال‌ها شامل موارد زیر است:

- word_count، longest_block، unique_word_ratio، repetition_penalty.
- link_density، list ratio، title/meta length.
- Persian char ratio، token purity، script consistency، language confidence.
- non-linguistic char ratio.
- extraction confidence top1/gap/variance.
- spam score و spam flags.
- page kind مثل article/list/feed.
- خروجی `skip_indexing` برای جلوگیری از ورود LOW quality به index.

این بخش یکی از قوی‌ترین اجزای کیفیت در برنامه است، چون کیفیت را فقط با یک معیار ساده نمی‌سنجد. با این حال، thresholdها عمدتاً heuristic هستند و باید با dataset برچسب‌خورده تنظیم شوند. برای موتور جستجوی عمومی، quality gate بدون evaluation دوره‌ای می‌تواند هم false positive داشته باشد، هم false negative.

### ۴.۶ Deduplication

در worker استفاده از canonical text hash، simhash و near duplicate similarity دیده می‌شود. این برای index بسیار مهم است، چون duplicateها در SERP باعث کاهش اعتماد کاربر می‌شوند. وضعیت این بخش خوب است، اما برای کیفیت search نهایی باید duplicate collapsing در زمان query هم وجود داشته باشد؛ شواهد مستقیم آن در repo مشاهده نشد.

### ۴.۷ Indexing

`opensearch_indexer.py` طراحی مناسبی برای ingestion دارد:

- batch indexing.
- retry برای status codeهای transient.
- DLQ برای داده‌های خراب یا exhausted.
- deterministic/idempotent document ID.
- Prometheus metrics.
- adapter ساده JSONL/stdin و قابلیت جایگزینی QueueConsumer.

ریسک اصلی این است که adapter پیش‌فرض production-grade streaming queue کامل نیست؛ بیشتر برای replay/batch مناسب است. برای production بهتر است Kafka/Redis Streams/SQS یا outbox DB-backed با exactly-once/at-least-once مشخص پیاده شود.

## ۵) آیا داده تولیدشده برای جستجوی باکیفیت کافی است؟

### ۵.۱ پاسخ دقیق

**برای مرحله‌ی «ساخت سند قابل ایندکس»، بله، ترکیب اجزا احتمالاً داده‌ای بهتر از یک crawler خام تولید می‌کند.** سیستم URLها را کنترل‌شده schedule می‌کند، HTML/XML را جدا می‌کند، متن اصلی را با چند سیگنال استخراج می‌کند، کیفیت و زبان را می‌سنجد، spam/low-quality را gate می‌کند، duplicate را تشخیص می‌دهد و indexer هم retry/DLQ دارد.

اما **برای تضمین اینکه وقتی کاربر جستجو می‌کند، نتایج واقعاً باکیفیت باشند، هنوز پاسخ «نه، تضمین‌شده نیست» است.** دلیل: کیفیت SERP حاصل ضرب چند لایه است:

1. coverage مناسب sourceها؛
2. freshness؛
3. extraction درست؛
4. quality gate دقیق؛
5. index mapping مناسب فارسی؛
6. analyzer فارسی، normalization، stemming/lemmatization یا حداقل tokenization درست؛
7. ranker relevance؛
8. authority/trust؛
9. diversity و duplicate collapsing؛
10. evaluation با query set واقعی؛
11. feedback loop.

در این repo شواهد خوبی برای مراحل ۱ تا ۴ و بخشی از ۵/ingestion وجود دارد، اما شواهد کافی برای مراحل ۶ تا ۱۱ دیده نشد.

### ۵.۲ نتیجه نهایی با درجه اطمینان

- **کیفیت داده خام/استخراج‌شده:** متوسط رو به خوب.
- **آمادگی برای ایندکس:** متوسط.
- **آمادگی برای search quality واقعی:** متوسط رو به پایین تا زمانی که ranker/evaluation/query layer کامل شود.
- **ریسک اصلی:** ممکن است index از نظر پاکی اسناد بهتر شود، اما کاربر هنوز نتایج «واقعاً باکیفیت» نبیند، چون ranking و relevance layer مشخص/اثبات‌شده نیست.

## ۶) نقاط قوت برجسته

1. **قرارداد مالکیت Radar ↔ Crawler واضح است.** این جلوی آشفتگی queue و lifecycle را می‌گیرد.
2. **Crawler فقط downloader ساده نیست.** شامل robots، sitemap/feed handling، parsing، dedup، quality، decision و metrics است.
3. **Quality decision چندمعیاره است.** فقط length یا keyword را نگاه نمی‌کند.
4. **زبان فارسی به‌صورت explicit وارد quality شده است.** Persian char ratio، token purity و language confidence برای هدف فارسی مهم‌اند.
5. **Indexer fail-safe دارد.** retry/DLQ باعث نمی‌شود داده خراب silent وارد یا گم شود.
6. **تست‌های crawler زیاد و سبز هستند.** ۱۵۶ تست پاس شد.

## ۷) نقاط ضعف و ریسک‌های جدی

### ۷.۱ نبود شواهد کافی از search/ranking layer

مهم‌ترین خلأ برای پاسخ به سؤال اصلی همین است. کیفیت داده شرط لازم است، اما کافی نیست. باید مشخص شود:

- query API کجاست؟
- OpenSearch mapping/analyzer فارسی چیست؟
- ranking formula چیست؟
- آیا freshness/authority/quality_score وارد score می‌شود؟
- آیا duplicate collapse در نتایج اعمال می‌شود؟
- آیا evaluation set برای فارسی وجود دارد؟

### ۷.۲ heuristic بودن thresholdهای کیفیت

Thresholdهایی مثل حد word_count، link_density، spam score و language confidence منطقی‌اند، اما بدون gold dataset ممکن است برای سایت‌های واقعی خطا کنند. برای مثال صفحات خبری کوتاه، اطلاعیه‌ها، صفحات live، یا مقاله‌های چندرسانه‌ای ممکن است اشتباه LOW شوند.

### ۷.۳ ریسک ingestion production

Indexer interface خوب است، اما adapter پیش‌فرض stdin/jsonl برای production continuous ingestion کافی نیست مگر این‌که در deployment adapter دیگری تزریق شود.

### ۷.۴ پیکربندی محیط Radar مشکل دارد

اجرای `python core/checks/check_radar_env_alignment.py` شکست خورد و متغیرهای compose را ناشناخته نسبت به config aliases گزارش کرد. این یعنی احتمال drift بین docker-compose و config وجود دارد.

### ۷.۵ UI test script ندارد

`npm test -- --run` در UI شکست خورد، چون script تست تعریف نشده است. این الزاماً bug runtime نیست، اما برای اطمینان UI/contract ضعف محسوب می‌شود.

## ۸) پیشنهادهای اولویت‌دار برای رسیدن به نتایج واقعاً باکیفیت

### P0 — تعریف search quality contract

یک سند و تست end-to-end بسازید که مشخص کند سند نهایی index چه فیلدهایی دارد:

- `url`, `canonical_url`, `title`, `clean_text`, `summary`, `lang`, `quality_score`, `content_quality`, `spam_score`, `source_id`, `source_authority`, `published_at`, `fetched_at`, `freshness_score`, `duplicate_group_id`, `extraction_confidence`.

### P0 — OpenSearch mapping/analyzer فارسی

برای فارسی باید حداقل این موارد روشن شود:

- normalizer برای ی/ک عربی و فارسی؛
- حذف نیم‌فاصله/مدیریت ZWNJ؛
- tokenizer مناسب؛
- stopword فارسی؛
- field boosting برای title/meta/body؛
- rank feature برای quality/freshness/authority.

### P0 — Search API و ranker

اگر وجود ندارد، اضافه شود. اگر وجود دارد، مستند و تست شود:

- query parsing؛
- BM25 + boosts؛
- quality gate در query time؛
- freshness boost؛
- source diversity؛
- duplicate collapsing؛
- safe fallback برای queryهای کوتاه/ambiguous.

### P1 — Evaluation dataset

یک مجموعه query فارسی با قضاوت انسانی بسازید:

- ۱۰۰ query پرتکرار؛
- ۱۰ نتیجه candidate برای هر query؛
- labelهای `perfect/good/fair/bad/spam`؛
- معیارهای NDCG@10، MRR، Precision@5، spam@10.

بدون این، «واقعاً باکیفیت» قابل اثبات نیست.

### P1 — Calibration quality thresholds

با corpus واقعی فارسی، thresholdها را calibrate کنید:

- word_count برای خبر کوتاه/مقاله/صفحه محصول جدا شود؛
- feed/list detection با false positive audit شود؛
- language confidence برای صفحات mixed فارسی/انگلیسی تنظیم شود.

### P1 — Production ingestion queue

QueueConsumer production مثل Kafka/Redis Streams/Postgres outbox اضافه شود و contract ack/nack/dead-letter تست integration داشته باشد.

### P2 — Human review و active learning

صفحات مرزی با `quality_confidence` پایین وارد review شوند. خروجی review برای تنظیم ruleها یا آموزش ML ranker استفاده شود.

## ۹) نتیجه‌گیری نهایی

**ترکیب فعلی اجزا داده‌ای تولید می‌کند که برای ایندکس اولیه و ساخت corpus نسبتاً تمیز مناسب است.** این داده احتمالاً از crawl خام، بسیار باکیفیت‌تر است، چون extraction، language detection، spam gate، duplicate handling و DLQ دارد.

اما **این ترکیب به‌تنهایی تضمین نمی‌کند کاربر هنگام جستجو نتایج واقعاً باکیفیت ببیند.** برای رسیدن به آن، باید لایه search/ranking/evaluation کامل و قابل‌اندازه‌گیری شود. در وضعیت فعلی، من سیستم را «crawler و document-quality pipeline خوب، ولی search-quality product ناقص» ارزیابی می‌کنم.

## ۱۰) شواهد اجرایی بررسی

- `python -m pytest services/JooyaCrawler/tests -q` → ۱۵۶ تست پاس، ۲۰ warning.
- `python -m pytest services/JooyaCrawler/tests/test_content_quality.py services/JooyaCrawler/tests/test_html_extractor.py services/JooyaCrawler/tests/test_decision_engine.py services/JooyaCrawler/tests/test_opensearch_indexer.py -q` → ۲۴ تست پاس، ۱ warning.
- `python core/checks/check_radar_env_alignment.py` → شکست به‌علت متغیرهای compose ناشناخته نسبت به config aliases.
- `cd services/jooya_radar_ui && npm test -- --run` → شکست به‌علت نبود script تست.

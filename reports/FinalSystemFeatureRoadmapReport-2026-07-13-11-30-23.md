# گزارش نهایی بررسی دقیق گزارش‌ها، سیستم و نقشه راه ویژگی‌های Jooya

## ۱) شناسنامه گزارش

- **JobName:** `FinalSystemFeatureRoadmap`
- **تاریخ/زمان تولید:** `2026-07-13-11-30-23` UTC
- **درخواست:** مطالعه همه گزارش‌ها، تمرکز ویژه بر گزارش‌های جدیدتر، بررسی دقیق سیستم، استخراج ویژگی‌های مطرح‌شده، اولویت‌بندی، فازبندی و برآورد زمانی.
- **دامنه بررسی:** پوشه `reports/`، سرویس‌های `JooyaCrawler`، `jooya_radar`، `jooya_radar_ui`، سرویس `opensearch_indexer.py`، فایل‌های compose/monitoring و قرارداد داده.
- **روش بررسی:** مرور فهرست کامل گزارش‌ها، مطالعه عمیق گزارش‌های جدید ۲۰۲۶-۰۷-۱۳ و گزارش‌های جامع ۲۰۲۶-۰۶، کنترل شواهد در کد، مدل‌ها، تست‌ها و پیکربندی‌ها.

## ۲) خلاصه مدیریتی نهایی

Jooya اکنون یک سامانه نسبتاً بالغ برای **خزش، مدیریت frontier، استخراج متن، تشخیص کیفیت محتوا، تشخیص زبان، تشخیص اسپم اولیه، dedup exact/near، ذخیره خروجی در PostgreSQL/MongoDB، ایندکس‌سازی پایه OpenSearch، API مدیریتی Radar و UI عملیاتی** است. نقطه قوت اصلی پروژه، شکل‌گیری ستون فقرات crawler/radar و ایجاد تعداد زیادی گزارش اصلاحی و ممیزی است؛ اما گزارش‌های جدید نشان می‌دهند مسیر محصول از «crawler و index hygiene» به سمت «search quality و ranking واقعی» هنوز تکمیل نشده است.

نتیجه نهایی:

1. **سیستم برای MVP عملیاتی crawl/index آماده‌تر از قبل است.**
2. **برای موتور جستجوی باکیفیت و ranking جدی هنوز شکاف‌های P0 دارد.**
3. **ویژگی‌های موجود بیشتر gating/filtering هستند تا rank signal.**
4. **امنیت، عملیات production، migration governance، integration CI و observability alerting باید قبل از scale جدی محکم شوند.**
5. **فاز بعدی باید Feature Contract رسمی، Search Document Contract، freshness/authority و evaluation را به سیستم اضافه کند.**

## ۳) گزارش‌های جدیدتر و جمع‌بندی دقیق آن‌ها

### ۳.۱ `FeatureContractReviewReport-2026-07-13-11-22-02.md`

این گزارش مهم‌ترین و جدیدترین سند جهت‌گیری feature است. جمع‌بندی آن این است که سیستم فعلی در هسته crawl/content/quality/dedup قابل قبول است، اما Feature Contract پیشنهادی فراتر از وضعیت فعلی است. مهم‌ترین نکات:

- Identity تا حد متوسط وجود دارد: `url`، `canonical_url`، `source_id`، `hash_text`، `hash_html` و fingerprint نزدیک.
- Crawl features متوسط هستند: frontier، priority، depth، status، fetched_at و خطاها وجود دارند.
- Freshness ناقص است: `fetched_at` هست اما `published_at`، `modified_at`، `change_rate` و `freshness_score` نیست.
- Content و language نسبتاً خوب‌اند.
- Spam و duplicate در سطح heuristic و پایه خوب‌اند.
- Authority، semantic، ranking، user signals و evaluation تقریباً غایب یا بسیار ابتدایی‌اند.
- Operational features بخشی وجود دارد، ولی feature/schema versioning کامل نیست.

### ۳.۲ `RankingFeatureReadinessReport-2026-07-13-11-00-28.md`

این گزارش صریحاً پاسخ می‌دهد که featureهای فعلی برای ranking آینده کافی نیستند. featureهای فعلی برای این کارها مناسب‌اند:

- حذف محتوای کم‌کیفیت با `skip_indexing`.
- حذف duplicate exact/near.
- کاهش وزن spam.
- کنترل زبان و کیفیت extraction.
- index hygiene و quality-aware indexing.

اما برای ranking جدی کمبودهای اساسی دارد:

- سیگنال‌های query-document relevance.
- BM25 field boost روی title/body/headings/meta.
- semantic similarity و embeddings.
- freshness واقعی محتوا.
- authority/source reputation.
- link graph و anchor text ورودی.
- topic/entity signals.
- click/engagement feedback.
- human evaluation labels.

### ۳.۳ `QualitySearchSystemAuditReport-2026-07-13-10-53-13.md`

این گزارش بلوغ search quality را بررسی می‌کند و نشان می‌دهد Jooya هنوز بیشتر در مرحله **ساخت corpus تمیز** است تا **موتور رتبه‌بندی کامل**. مهم‌ترین برداشت‌ها:

- extraction و quality scoring نسبتاً خوب پیش رفته‌اند.
- dedup، spam و language gate برای پاکیزگی index مناسب‌اند.
- ranking quality، evaluation و feedback loop باید مستقل طراحی شوند.
- نیاز به query set، relevance judgments و metric pipeline جدی است.

### ۳.۴ `SystemIntelligenceMaturityReport-2026-07-13-10-05-24.md`

این گزارش سطح هوشمندی سیستم را بررسی می‌کند. نتیجه ضمنی این است که سیستم دارای heuristic intelligence قابل توجه در crawl/extraction/quality است، اما هنوز از نظر semantic intelligence و learning loop بالغ نیست:

- rule-based و heuristic-based intelligence وجود دارد.
- ML/embedding در حد اشاره و آماده‌سازی آینده است.
- feedback-driven ranking وجود ندارد.
- لازم است هوشمندی از extraction به retrieval/ranking/evaluation توسعه یابد.

### ۳.۵ `SystemDeepReviewReport-2026-07-13-09-48-57.md`

این گزارش جامع‌ترین تصویر عملیاتی را ارائه می‌دهد. امتیازهای تقریبی آن:

- ثبات: حدود ۶.۸ از ۱۰.
- تاب‌آوری: حدود ۶.۵ از ۱۰.
- بلوغ پروژه: حدود ۶.۷ از ۱۰.

ریسک‌های مهم:

- secretهای production و پیش‌فرض‌ها.
- نبود HA/DR رسمی.
- drift احتمالی schema بین Radar Alembic و Crawler auto-init/Tortoise.
- rate limit محلی و غیرتوزیع‌شده.
- نبود integration CI کامل.
- bootstrapping شکننده compose با external network/absolute volume.
- پوشش تست UI پایین.
- healthcheck و alerting رسمی ناکامل.

### ۳.۶ `CrawlerTestReport-2026-07-13-094400.md`

این گزارش نشان می‌دهد crawler تست‌های متعددی دارد و حوزه‌هایی مثل extraction، worker، robots، XML، OpenSearch indexer، schema sync و resilience بررسی شده‌اند. با این حال، تست end-to-end با سرویس‌های واقعی و CI رسمی همچنان نیاز جدی است.

## ۴) برداشت از گزارش‌های قدیمی‌تر مهم

گزارش‌های فروردین تا خرداد مسیر تکامل سیستم را نشان می‌دهند:

- **StorageReport و FullReport:** معماری ذخیره‌سازی PostgreSQL/Mongo/OpenSearch و ریسک retention/migration/batching را مشخص کرده‌اند.
- **QueueSoTReport، FrontierBulkUpsertReport، FrontierIndexOptimizationReport:** frontier به سمت source of truth واحد و upsert/index بهتر رفته است.
- **DataRetentionPolicyReport و MongoIndexAuditReport:** نیاز به retention و index governance را مطرح کرده‌اند.
- **Auth* و JwtAuthRotation/AuthDefaultDeny:** احراز هویت، middleware، hash password، refresh token و default deny را تقویت کرده‌اند.
- **OpenSearchIndexerReport:** indexer از حالت خالی به pipeline bulk/retry/DLQ-like operational path نزدیک شده است.
- **RadarTestingLayersReport:** تست‌های Radar و API contract را تقویت کرده است.
- **ObservabilityDashboardReport و CorrelationIdPropagationReport:** trace_id، metrics، dashboard و لاگ‌پذیری را بهتر کرده‌اند.

## ۵) وضعیت واقعی سیستم بر اساس کد

### ۵.۱ معماری سرویس‌ها

- `JooyaCrawler`: مسئول fetch، parsing، quality features، dedup، ذخیره page metadata، Mongo storage، worker و interaction با frontier.
- `jooya_radar`: API مدیریتی، source/frontier/stats/scheduler/robots/auth، Alembic migrations و service/repository pattern.
- `jooya_radar_ui`: UI React/Vite برای overview، sources، stats، discovery، frontier، scheduler، inspector و health.
- `opensearch_indexer.py`: سرویس مستقل bulk indexing با idempotent document id، retries و metrics.
- `core/docker-compose.yml`: اجرای Postgres، Mongo، OpenSearch، dashboards/monitoring و سرویس‌ها.

### ۵.۲ داده و storage

- PostgreSQL برای داده‌های تراکنشی Radar و metadataهای crawler استفاده می‌شود.
- MongoDB برای HTML/text خام و payloadهای بزرگ استفاده می‌شود.
- OpenSearch هدف retrieval/index است.
- جداسازی `PageMetadata` و `PageMetadataAnalytics` تصمیم معماری درستی است؛ hot-path و analytics از هم جدا شده‌اند.

### ۵.۳ search/index readiness

- indexer وجود دارد و تست دارد.
- اما search document contract و ranking field boosts هنوز محصولی/قراردادی نشده‌اند.
- schema فعلی برای hygiene مناسب است ولی برای scoring کامل کافی نیست.

### ۵.۴ امنیت و عملیات

- احراز هویت و JWT/refresh token نسبتاً تقویت شده‌اند.
- ریسک باقی: secretهای پیش‌فرض، Grafana default، rate limit محلی، نبود fail-fast کامل برای production misconfig.
- health endpoint و dashboard وجود دارد، اما alert rule/runbook/DR کامل نیست.

### ۵.۵ تست و کیفیت

- تست Python برای crawler و radar قابل توجه است.
- UI contract/type checks وجود دارد، اما تعداد تست UI کم است.
- integration CI با سرویس‌های واقعی باید اضافه شود.

## ۶) لیست ویژگی‌های نوشته‌شده یا مطرح‌شده در گزارش‌ها

### ۶.۱ ویژگی‌های موجود یا تا حد زیادی پیاده‌سازی‌شده

#### Crawl و Frontier

- تعریف source با نوع/seed/sitemap/policy/priority/active.
- frontier با status lifecycle، priority، depth، schedule و task kind.
- bulk upsert و indexهای frontier.
- scheduler و force recrawl.
- robots cache و robots worker.
- source stats و success rate.
- correlation id propagation.

#### Fetch/Parsing/Extraction

- HTML extraction.
- XML/sitemap parsing.
- feed/category detection.
- page kind detection.
- block ranking و sentence ranking.
- text/html size guards.
- non-html skip.
- process pool برای کاهش blocking.

#### Content Quality و Language

- `content_score` و `content_quality`.
- `quality_confidence`.
- `word_count`، `text_length`، `html_length`، `longest_block`.
- `link_density`، `boilerplate_ratio`.
- `unique_word_ratio` و repetition penalty.
- `language_confidence`، token purity، script consistency و language gate.

#### Spam و Dedup

- `spam_score` و `spam_flags`.
- spam gate.
- `hash_text` و `hash_html`.
- near-duplicate fingerprint/simhash.
- exact/near duplicate flags.
- `duplicate_of_page_id`.
- `skip_indexing` به عنوان gate اصلی index.

#### Storage و Indexing

- PostgreSQL برای crawler metadata و Radar domain models.
- MongoDB برای raw HTML/text.
- gzip/truncate guardrail برای payloadهای بزرگ.
- PageMetadata/PageMetadataAnalytics split.
- OpenSearch bulk upsert indexer.
- retry/backoff و metrics برای indexer.

#### API/UI/Auth

- Radar API با FastAPI.
- healthz/readyz.
- error contract و trace_id.
- JWT auth، refresh token، password hashing و auth middleware.
- default-deny auth و whitelist redesign.
- UI صفحات overview/sources/source-detail/stats/discovery/frontier/scheduler/url-inspector/health.
- generated OpenAPI types و contract drift check.

#### Observability/Operations

- Prometheus metrics.
- Grafana dashboard برای crawler/content observability.
- Loki/Promtail config.
- queue lag/error/indexability metrics.
- retention برای برخی eventها و errorها.
- degraded startup و readiness retry.
- adaptive worker manager/backpressure controller.

### ۶.۲ ویژگی‌های نیمه‌کاره یا نیازمند تکمیل

- Search Document Contract رسمی.
- Feature Registry و schema_version/feature_version.
- `normalized_url` persist شده.
- `canonical_group_id` و `duplicate_group_id`.
- `published_at`، `modified_at` و freshness scoring.
- heading/meta/OG/schema.org/robots_meta structured extraction.
- summary/readability/sentence_count/paragraph_count.
- inbound link aggregation و anchor graph.
- source/domain authority.
- distributed rate limiting.
- formal DLQ و retry budget.
- backup/restore scripts و DR runbook.
- compose bootstrapping self-contained.
- full service healthchecks.
- alert rules و SLO/SLI رسمی.
- UI test coverage.
- integration CI با Postgres/Mongo/OpenSearch.

### ۶.۳ ویژگی‌های غایب ولی ضروری برای آینده

- Query-time relevance features.
- BM25 boost per field.
- phrase/proximity scoring مخصوص فارسی.
- semantic embeddings و vector search یا reranking.
- topic classification و named entity extraction.
- authority/trust/PageRank/HostRank.
- engagement feedback: impressions/clicks/CTR/dwell/pogo-sticking.
- relevance labels و evaluation pipeline.
- online/offline metrics: NDCG/MRR/Precision@k/Recall@k.
- A/B testing یا experiment framework.
- personalization/location preference در صورت نیاز محصول.

## ۷) اولویت‌بندی نهایی

### P0 — حیاتی، قبل از توسعه جدی search/ranking یا production scale

1. **Search Document Contract و Feature Contract رسمی**
   - تعریف فیلدهای index شامل identity، title، clean_text، meta_description، headings، source/domain، freshness، quality، spam، language، duplicate و page kind.
   - اضافه کردن schema_version و feature_version.

2. **Production hardening امنیتی**
   - fail-fast روی secretهای پیش‌فرض.
   - حذف admin/admin از Grafana در production.
   - policy روشن برای env/secret manager.

3. **Integration CI و smoke test end-to-end**
   - Radar + Crawler + Postgres + Mongo + OpenSearch.
   - سناریو: create source → schedule → fetch/mock → persist → index → stats.

4. **Migration/schema governance**
   - کاهش drift بین Alembic و Tortoise auto-init.
   - migration versioned برای crawler یا مالکیت schema شفاف.

5. **Freshness پایه**
   - استخراج و ذخیره `published_at` و `modified_at`.
   - `content_recency_score` و crawl lag.

6. **Evaluation baseline**
   - query set اولیه فارسی.
   - judgments انسانی سبک.
   - metric pipeline اولیه.

### P1 — مهم، پس از تثبیت P0

1. **Ranking پایه lexical**
   - BM25 field boost برای title/body/headings/meta.
   - phrase/proximity فارسی.
   - soft boost کیفیت/زبان/اسپم/freshness.

2. **Authority و Link Graph v1**
   - inbound aggregation.
   - anchor text ورودی.
   - source/domain reputation.

3. **Distributed operations**
   - Redis/Postgres-backed rate limiter.
   - formal DLQ و retry budget.
   - alert rules برای queue lag/error/5xx/disk/db/indexer.

4. **UI و Admin UX ارتقاء**
   - dashboard وضعیت indexing و کیفیت corpus.
   - صفحات inspection برای document features.
   - تست‌های UI بیشتر.

### P2 — رشد کیفیت جستجو و ML

1. **Semantic search/reranking**
   - embeddings فارسی/چندزبانه.
   - semantic similarity.
   - hybrid lexical+semantic retrieval.

2. **Topic/entity intelligence**
   - topic tags.
   - NER و entity salience.
   - intent/category confidence.

3. **Feedback loop**
   - impressions/clicks/CTR/dwell.
   - query reformulation.
   - offline training data.

4. **Capacity/DR/HA**
   - backup/restore automation.
   - OpenSearch snapshot.
   - HA deployment plan.

### P3 — بلوغ بلندمدت محصول

1. **Learning-to-rank یا reranker پیشرفته.**
2. **Experiment framework و A/B testing.**
3. **Personalization/geo/language preference در صورت نیاز.**
4. **Data warehouse/lake برای analytics و model training.**
5. **ADRها و runbookهای کامل production.**

## ۸) فازبندی پیشنهادی با برآورد زمانی

> برآوردها برای تیم کوچک ۲ تا ۴ نفره با دانش فعلی پروژه است. اگر فقط یک نفر اجرا کند، معمولاً ۱.۸ تا ۲.۵ برابر زمان لازم است.

### فاز ۰ — تثبیت فوری و تصمیم‌گیری معماری

- **مدت:** ۱ تا ۲ هفته
- **اولویت:** P0
- **خروجی‌ها:**
  - سند رسمی Search Document Contract v1.
  - سند Feature Contract v1 با schema_version/feature_version.
  - تصمیم مالکیت migration crawler/radar.
  - policy امنیتی production secret.
  - تعریف smoke scenario رسمی.
- **ریسک کاهش‌یافته:** drift، ambiguity، تصمیم‌های پراکنده و حرکت بدون قرارداد.

### فاز ۱ — Hardening عملیاتی و CI

- **مدت:** ۲ تا ۳ هفته
- **اولویت:** P0
- **خروجی‌ها:**
  - fail-fast برای secretهای پیش‌فرض در production.
  - compose healthcheck کامل‌تر.
  - integration CI با سرویس‌های واقعی یا testcontainers/docker compose.
  - smoke test end-to-end.
  - alert rules پایه برای Prometheus/Grafana.
  - bootstrap script برای network/volume یا compose self-contained.
- **ریسک کاهش‌یافته:** regression پنهان، deploy شکننده، downtime ساده، misconfig امنیتی.

### فاز ۲ — تکمیل featureهای index/ranking پایه

- **مدت:** ۳ تا ۵ هفته
- **اولویت:** P0/P1
- **خروجی‌ها:**
  - `normalized_url`، `document_id` پایدار، canonical/duplicate group.
  - `published_at`/`modified_at`/freshness score.
  - structured headings/meta description/schema hints.
  - index document v1 در OpenSearch.
  - lexical ranking baseline با field boosts.
  - quality/spam/language/freshness soft boosts.
- **ریسک کاهش‌یافته:** search result ضعیف، نبود freshness، نبود contract index.

### فاز ۳ — Evaluation و Search Quality Loop

- **مدت:** ۲ تا ۴ هفته
- **اولویت:** P0/P1
- **خروجی‌ها:**
  - query set فارسی اولیه.
  - relevance labels با reason codes.
  - محاسبه NDCG/MRR/Precision@k.
  - گزارش مقایسه baselineها.
  - dashboard کیفیت corpus و ranking.
- **ریسک کاهش‌یافته:** تصمیم‌گیری بر اساس حس به جای metric.

### فاز ۴ — Authority/Graph و بهبود ranking

- **مدت:** ۴ تا ۶ هفته
- **اولویت:** P1
- **خروجی‌ها:**
  - inbound link aggregation.
  - anchor text index.
  - source/domain trust score اولیه.
  - HostRank/PageRank ساده یا reputation heuristic.
  - duplicate/canonical-aware link aggregation.
- **ریسک کاهش‌یافته:** بالا آمدن صفحات keyword-rich کم‌اعتبار.

### فاز ۵ — Semantic و هوشمندی محتوایی

- **مدت:** ۶ تا ۱۰ هفته
- **اولویت:** P2
- **خروجی‌ها:**
  - embedding pipeline.
  - vector/hybrid retrieval یا reranking.
  - topic/entity extraction.
  - semantic evaluation.
  - بهینه‌سازی هزینه inference/storage.
- **ریسک کاهش‌یافته:** ضعف synonym/intent matching و جستجوی فارسی پیچیده.

### فاز ۶ — Feedback، scale و production maturity

- **مدت:** ۶ تا ۱۲ هفته
- **اولویت:** P2/P3
- **خروجی‌ها:**
  - click/impression telemetry.
  - CTR position-normalized و dwell proxy.
  - LTR/reranker data foundation.
  - backup/restore و DR drills.
  - HA deployment plan.
  - A/B testing اولیه.
- **ریسک کاهش‌یافته:** رشد بدون یادگیری، outageهای پرهزینه، کیفیت ثابت و غیرقابل بهبود.

## ۹) نقشه راه اجرایی پیشنهادی ۹۰ روزه

### ماه اول

- نهایی‌کردن contractها.
- رفع hardening امنیتی.
- اضافه‌کردن integration CI و smoke test.
- شروع freshness و document_id/canonical group.

### ماه دوم

- تکمیل Search Document v1.
- lexical ranking baseline.
- evaluation baseline.
- dashboard کیفیت search/index.

### ماه سوم

- link graph/authority v1.
- بهبود ranking با freshness/authority/quality boosts.
- شروع proof-of-concept semantic embeddings.
- تعریف telemetry برای feedback پس از launch.

## ۱۰) ریسک‌های اصلی و اقدام پیشنهادی

| ریسک | شدت | اقدام |
|---|---:|---|
| نبود Search Document Contract | خیلی بالا | فاز ۰، contract v1 و تست drift |
| featureهای ناکافی برای ranking | خیلی بالا | فاز ۲ و ۳، lexical baseline + evaluation |
| secretهای پیش‌فرض production | بالا | fail-fast و secret manager/env policy |
| migration drift | بالا | migration governance واحد |
| نبود integration CI | بالا | docker compose/testcontainers smoke |
| نبود freshness واقعی | بالا | published/modified extraction |
| نبود authority | متوسط تا بالا | graph/reputation v1 |
| rate limit محلی | متوسط | shared limiter |
| UI test پایین | متوسط | تست صفحات critical و contract UI |
| نبود HA/DR | متوسط تا بالا برای production | backup/restore و HA plan |

## ۱۱) تصمیم‌های معماری پیشنهادی

1. **قرارداد سند جستجو باید مستقل از schema داخلی crawler باشد.** crawler می‌تواند featureهای زیادی داشته باشد، اما indexer باید contract واضح و versioned مصرف کند.
2. **Featureهای gating و ranking جدا شوند.** `skip_indexing` و spam/language gates برای حذف‌اند؛ relevance/authority/freshness برای رتبه‌بندی‌اند.
3. **Evaluation قبل از semantic/ML سنگین ساخته شود.** بدون metric، semantic ممکن است هزینه ایجاد کند اما کیفیت را اثبات نکند.
4. **migration مالک واحد لازم دارد.** اگر crawler همچنان Tortoise auto-init داشته باشد، باید فقط bootstrap dev باشد نه مسیر production schema evolution.
5. **OpenSearch باید field strategy رسمی داشته باشد.** title/headings/body/meta/anchors باید analyzer و boost جدا داشته باشند، مخصوصاً برای فارسی.
6. **Observability باید از dashboard به alert/runbook برسد.** metric بدون alert عملیاتی کافی نیست.

## ۱۲) جمع‌بندی نهایی

Jooya اکنون از نظر crawl و index hygiene در وضعیت امیدوارکننده‌ای است. پروژه طی گزارش‌های متعدد بسیاری از ضعف‌های اولیه مثل auth، queue consistency، schema sync، dedup، quality metrics، observability و OpenSearch indexing را بهبود داده است. با این حال، آخرین گزارش‌ها هم‌صدا می‌گویند که مسیر بعدی نباید صرفاً افزودن featureهای پراکنده باشد؛ بلکه باید با **قرارداد رسمی feature/search document، evaluation قابل اندازه‌گیری، freshness و authority** شروع شود.

اگر هدف کوتاه‌مدت فقط crawler و corpus تمیز است، سیستم نزدیک به مرحله قابل اتکا است. اگر هدف موتور جستجوی جدی است، فازهای ۰ تا ۳ باید قبل از ادعای quality ranking اجرا شوند. پیشنهاد نهایی این است که تیم در ۳۰ روز آینده فقط روی **contract + hardening + CI + freshness/index document v1** تمرکز کند و سپس ranking و semantic را مرحله‌ای جلو ببرد.

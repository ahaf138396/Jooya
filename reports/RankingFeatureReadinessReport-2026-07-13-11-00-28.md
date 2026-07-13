# گزارش ممیزی آمادگی Featureهای ذخیره‌شده برای Ranking آینده

## ۱) مشخصات گزارش

- **JobName:** `RankingFeatureReadiness`
- **تاریخ/زمان تولید:** `2026-07-13` UTC
- **سؤال اصلی:** آیا Featureهایی که امروز ذخیره می‌شود، برای Ranking فردا کافی هستند؟
- **دامنه بررسی:** مدل‌های ذخیره‌سازی crawler، feature extraction، decision engine، worker persistence، OpenSearch indexer، قرارداد داده Radar ↔ Crawler، و خلأهای لازم برای ranking/search-quality آینده.

## ۲) پاسخ کوتاه و دقیق

**پاسخ کوتاه: خیر، Featureهای فعلی برای Ranking فردا «کافی» نیستند؛ اما برای مرحله‌ی قبل از ranking، یعنی filtering/indexability و quality gating، پایه‌ی خوبی محسوب می‌شوند.**

Featureهایی که امروز ذخیره می‌شوند، بیشتر از جنس **کیفیت سند، سلامت extraction، زبان، spam، duplicate و routing/canonicalization** هستند. این‌ها برای حذف سندهای بد، جلوگیری از آلودگی index، و ساخت یک corpus تمیز ضروری‌اند؛ اما ranker آینده برای تولید نتایج واقعاً مرتبط به query به Featureهای بیشتری نیاز دارد: relevance/query-document signals، freshness دقیق، authority/source reputation، engagement/click feedback، semantic embeddings، anchor/link graph، topical classification، و field-level retrieval features.

بنابراین جمع‌بندی من:

| پرسش | پاسخ |
| --- | --- |
| آیا featureهای فعلی برای **حذف سندهای بد** کافی‌اند؟ | نسبتاً بله، با نیاز به calibration. |
| آیا برای **ایندکس اولیه و boost ساده کیفیت** کافی‌اند؟ | تا حدی بله. |
| آیا برای **ranking جدی فردا** کافی‌اند؟ | خیر. |
| آیا ساختار ذخیره‌سازی قابلیت توسعه دارد؟ | بله، ولی schema باید با ranking contract کامل شود. |

## ۳) Featureهایی که امروز واقعاً ذخیره می‌شوند

### ۳.۱ Core metadata در `PageMetadata`

این جدول برای اطلاعات سبک و hot-path طراحی شده است. Featureهای مهم ذخیره‌شده:

- `canonical_url`: کمک به canonicalization و جلوگیری از index شدن نسخه‌های تکراری.
- `extractor_version`: امکان ردیابی تغییرات extraction در طول زمان.
- `is_feed`, `is_feed_hint_by_url`, `is_feed_detected_by_content`, `document_kind_detected`, `is_feed_or_category`: تشخیص نوع سند و کنترل indexability.
- `skip_indexing`: flag حیاتی برای حذف سندهای LOW quality یا duplicate از index.
- `hash_text`, `hash_html`, `near_dup_fingerprint`: پایه‌ی exact/near dedup.
- `page_domain`, `source_id`: routing و تحلیل منبع/دامنه.
- `is_exact_duplicate`, `is_near_duplicate`, `duplicate_of_page_id`: کنترل duplicate در سطح corpus.

ارزیابی: این دسته برای ranking مستقیم کافی نیست، اما برای **index hygiene** بسیار مهم است.

### ۳.۲ Analytics metadata در `PageMetadataAnalytics`

Featureهای ذخیره‌شده در این جدول بیشتر کیفیت/زبان/spam/extraction را پوشش می‌دهند:

- طول و ساختار: `html_length`, `text_length`, `word_count`, `longest_block`, `link_count`, `link_density`.
- تنوع متن: `unique_word_ratio`, `unique_word_ratio_norm`, `unique_word_ratio_raw`, `repetition_penalty`, `short_word_ratio`.
- کیفیت extraction: `quality_confidence`, `extraction_method`, `boilerplate_ratio`.
- کیفیت محتوا: `content_score`, `content_quality`.
- زبان: `language_confidence`, `language_token_purity`, `language_script_consistency`, `language_gate_triggered`.
- duplicate: `near_dup_score`.
- spam: `spam_score`, `spam_flags`, `spam_gate_triggered`.
- `keywords`: فیلد JSON وجود دارد، اما در مسیر فعلی شواهد قوی از استخراج/پر شدن منظم keywordها دیده نشد.

ارزیابی: این‌ها برای **quality-aware indexing** مناسب‌اند، اما برای ranking کافی نیستند چون به query وابسته نیستند و authority/freshness/engagement/semantic را کامل پوشش نمی‌دهند.

### ۳.۳ PageDecision

در `PageDecision` فقط snapshot تصمیم ذخیره می‌شود:

- `decision_version`
- `content_quality`
- `content_score`
- `skip_indexing`
- `decided_at`

ارزیابی: این جدول برای audit و replay تصمیم‌ها خوب است، اما ranker آینده نباید فقط با این سه مقدار کار کند. این‌ها بیشتر gate هستند، نه ranking signal کامل.

### ۳.۴ CrawledPage

در `CrawledPage` اطلاعات پایه ذخیره می‌شود:

- `url`
- `status_code`
- `title`
- `content_preview`
- `fetched_at`

ارزیابی: `title` و `fetched_at` برای retrieval/ranking مهم‌اند، اما `content_preview` جایگزین متن کاملِ قابل retrieval نیست و `published_at`/`updated_at` واقعی صفحه وجود ندارد.

## ۴) Featureهای فعلی در چه rankingهایی قابل استفاده‌اند؟

### ۴.۱ قابل استفاده برای hard filtering

Featureهای فعلی برای این موارد خوب‌اند:

- حذف `skip_indexing=true`.
- حذف/کاهش وزن spam با `spam_score` و `spam_gate_triggered`.
- حذف duplicate با `is_exact_duplicate`, `is_near_duplicate`, `duplicate_of_page_id`.
- حذف feed/category با `is_feed_or_category`.
- حذف محتوای غیر فارسی یا کم‌اعتماد با language confidence.

### ۴.۲ قابل استفاده برای soft boosting

می‌توان برای boost ساده استفاده کرد:

- `content_score` و `content_quality`: boost کیفیت عمومی سند.
- `quality_confidence`: boost سندهایی که extraction مطمئن‌تری دارند.
- `text_length` و `word_count`: جلوگیری از boost محتوای بسیار کوتاه.
- `link_density` و `boilerplate_ratio`: کاهش وزن صفحات لینک‌محور/boilerplate.
- `fetched_at`: freshness بسیار خام، اما نه freshness واقعی محتوا.

### ۴.۳ ناکافی برای ranking واقعی query-time

Ranking واقعی باید بداند query چیست و چرا یک سند برای آن query بهتر است. Featureهای فعلی عمدتاً **query-independent** هستند. بنابراین برای این موارد کافی نیستند:

- تشخیص relevance بین query و title/body/anchor.
- synonym/semantic matching.
- intent matching؛ مثلاً خبری، آموزشی، خرید، رسمی، دانلود، local.
- authority/trust در سطح source/domain/page.
- freshness واقعی نسبت به موضوع query.
- diversity در SERP.
- personalization یا location/language preference.
- click/user satisfaction feedback.

## ۵) Featureهای حیاتی که برای Ranking فردا کم هستند

### P0 — Search document contract و field-level retrieval features

باید مشخص شود سندی که وارد OpenSearch می‌شود دقیقاً چه فیلدهایی دارد و کدام فیلدها برای ranking استفاده می‌شوند. پیشنهاد minimum contract:

- `document_id`
- `url`
- `canonical_url`
- `title`
- `clean_text`
- `meta_description`
- `headings`
- `anchors_in`
- `anchors_out`
- `source_id`
- `domain`
- `published_at`
- `updated_at`
- `fetched_at`
- `content_score`
- `quality_confidence`
- `spam_score`
- `language_confidence`
- `duplicate_group_id`
- `page_kind`
- `topic_tags`
- `entities`

### P0 — Query-document relevance signals

Featureهای فعلی query-independent هستند. برای ranking نیاز است حداقل این سیگنال‌ها در retrieval یا re-ranking محاسبه شوند:

- BM25 برای `title`, `body`, `meta_description`, `headings` با boost جداگانه.
- phrase match و proximity برای queryهای چندکلمه‌ای فارسی.
- exact title match و partial title match.
- normalized query/document token overlap.
- entity overlap بین query و سند.
- semantic similarity با embedding فارسی/چندزبانه.

### P0 — Freshness واقعی

`fetched_at` تنها زمان crawl است، نه زمان انتشار یا به‌روزرسانی محتوا. برای ranking مخصوص queryهای خبری/زمان‌مند باید ذخیره شود:

- `published_at`
- `modified_at`
- `content_recency_score`
- `source_update_frequency`
- `crawl_freshness_lag_seconds`

### P0 — Authority و trust

Ranking بدون authority معمولاً صفحات کم‌کیفیت ولی keyword-rich را بالا می‌آورد. باید ذخیره/محاسبه شود:

- `source_authority_score`
- `domain_trust_score`
- `domain_spam_rate`
- `historical_quality_avg`
- `successful_crawl_rate`
- `robots_policy_reliability`
- لینک‌های ورودی/anchorهای ورودی در سطح corpus، یا حداقل source-level reputation دستی/نیمه‌خودکار.

### P1 — Link graph و anchor text

اکنون outbound links ذخیره می‌شود، اما برای ranking آینده باید link graph قابل مصرف ساخته شود:

- تعداد inbound links داخلی/بین‌دامنه‌ای.
- anchor textهای ورودی.
- PageRank/HostRank داخلی.
- duplicate/canonical group-aware link aggregation.

### P1 — Topic/entity signals

برای search quality فارسی، ذخیره topic/entity کمک بزرگی به ranking و diversity می‌کند:

- `topics`: سیاست، اقتصاد، فناوری، سلامت، ورزش و ...
- named entities: اشخاص، سازمان‌ها، مکان‌ها، محصولات.
- entity salience.
- category confidence.

### P1 — Engagement و feedback

برای ranking فردا، مخصوصاً پس از launch، باید telemetry ذخیره شود:

- impressions.
- clicks.
- CTR position-normalized.
- dwell time یا long-click proxy.
- pogo-sticking.
- query reformulation after click.
- block/report signals.

### P1 — Evaluation labels

بدون label انسانی نمی‌توان فهمید featureها کافی‌اند یا نه. لازم است ذخیره شود:

- query set.
- judged documents.
- label: perfect/good/fair/bad/spam.
- reason codes.
- evaluator agreement.

## ۶) ریسک‌های طراحی فعلی برای Ranking آینده

### ۶.۱ Featureها بیشتر gate هستند تا rank signal

`content_score`, `spam_score`, `language_confidence` و `skip_indexing` برای تمیز نگه داشتن index عالی‌اند، اما نمی‌گویند سند برای query کاربر چقدر مرتبط است. اگر ranker فقط با همین‌ها boost کند، ممکن است «سند تمیز ولی نامرتبط» بالاتر از «سند مرتبط ولی کوتاه» بیاید.

### ۶.۲ نبود published_at باعث خطای freshness می‌شود

برای queryهای خبری، `fetched_at` می‌تواند گمراه‌کننده باشد. صفحه‌ای قدیمی که امروز recrawl شده تازه به‌نظر می‌رسد، در حالی که محتوایش قدیمی است.

### ۶.۳ source authority وجود ندارد

بدون source/domain authority، spammerها می‌توانند با متن بلند، unique words و title مناسب بخشی از gateها را رد کنند.

### ۶.۴ keyword field مبهم است

`keywords` در schema هست، اما اگر producer مشخص، extraction policy، version، و کیفیت آن معلوم نباشد، ranker نمی‌تواند روی آن تکیه کند.

### ۶.۵ indexer schema-agnostic است

OpenSearch indexer هر document را doc_as_upsert می‌کند، اما در کد فعلی contract سخت‌گیرانه‌ای برای اینکه چه featureهایی باید در document نهایی باشند دیده نمی‌شود. این انعطاف خوب است، ولی برای ranking آینده خطرناک است چون mapping/ranker ممکن است feature لازم را پیدا نکند.

## ۷) ماتریس کفایت Featureهای فعلی برای Ranking

| دسته Feature | وضعیت فعلی | برای Ranking فردا کافی؟ | توضیح |
| --- | --- | --- | --- |
| URL/canonical/source/domain | خوب | نسبی | برای identity و grouping خوب است، authority کم است. |
| کیفیت متن/extraction | خوب | نسبی | برای boost/gate خوب است، relevance نیست. |
| زبان فارسی | خوب | نسبی | برای filtering و analyzer انتخابی خوب است. |
| spam/duplicate | خوب | نسبی | برای حذف و demotion خوب است، query ranker نیست. |
| freshness | ضعیف | خیر | فقط fetched_at دیده می‌شود؛ published_at/modified_at لازم است. |
| authority/trust | ضعیف | خیر | source/domain reputation لازم است. |
| query relevance | ضعیف | خیر | query-time featureها باید اضافه شوند. |
| semantic/entity/topic | ضعیف | خیر | برای فارسی و long-tail مهم است. |
| engagement feedback | غایب | خیر | برای یادگیری ranking پس از launch لازم است. |
| evaluation labels | غایب | خیر | بدون evaluation نمی‌توان کفایت را اثبات کرد. |

## ۸) پیشنهاد عملی برای تکمیل Feature Store آینده

### فاز ۱ — بدون ML سنگین، فوری و کم‌ریسک

1. `published_at` و `modified_at` را از HTML/meta/schema.org استخراج و ذخیره کنید.
2. `domain`, `normalized_url`, `canonical_group_id` و `duplicate_group_id` را استاندارد کنید.
3. `headings`, `meta_description`, `clean_text_length`, `title_length` را در سند index نهایی explicit کنید.
4. `source_quality_score` و `domain_spam_rate` را از آمار تاریخی بسازید.
5. OpenSearch mapping/analyzer فارسی و boosts پایه را version کنید.

### فاز ۲ — ranking-aware features

1. topic classifier سبک فارسی اضافه کنید.
2. entity extraction اضافه کنید.
3. semantic embedding برای title/body بسازید.
4. link graph و inbound anchor aggregation اضافه کنید.
5. query-time feature logging را فعال کنید.

### فاز ۳ — learning-to-rank

1. evaluation dataset بسازید.
2. feature logging برای query-document pairs ذخیره کنید.
3. baseline BM25+boost را با NDCG@10 بسنجید.
4. re-ranker سبک مثل LambdaMART یا neural reranker را فقط پس از داشتن label/telemetry اضافه کنید.

## ۹) پاسخ نهایی

**Featureهایی که امروز ذخیره می‌شود برای Ranking فردا کافی نیستند، چون عمدتاً سندمحور و کیفیت‌محورند، نه queryمحور و rankingمحور.**

اما این یک نقطه شروع بد نیست؛ برعکس، پایه‌ی خوبی برای index hygiene و جلوگیری از ورود محتوای خراب است. برای اینکه فردا ranker واقعاً بتواند نتایج خوب بدهد، باید از همین امروز feature contract آینده تعریف شود و featureهای زیر اضافه شوند: `published_at/modified_at`, source/domain authority, query-document relevance logging, field-level retrieval signals, semantic/entity/topic signals, link graph, engagement feedback و evaluation labels.

اگر بخواهم خیلی صریح امتیاز بدهم:

- **آمادگی Featureهای فعلی برای filtering/indexability:** ۷ از ۱۰
- **آمادگی برای boost ساده کیفیت در search:** ۵ از ۱۰
- **آمادگی برای ranking جدی و قابل ارزیابی:** ۳ از ۱۰

## ۱۰) شواهد اجرایی بررسی

- مدل‌های ذخیره‌سازی `PageMetadata`, `PageMetadataAnalytics`, `PageDecision`, `CrawledPage` بررسی شدند.
- مسیر persistence در worker برای ذخیره‌ی quality metrics، تصمیم‌ها، duplicate flags و metadata بررسی شد.
- `content_features.py`, `quality_adapter.py`, `decision_engine.py` و `opensearch_indexer.py` برای نوع featureهای تولیدی و نحوه مصرف سند بررسی شدند.
- تست انتخابی `python -m pytest services/JooyaCrawler/tests/test_content_quality.py services/JooyaCrawler/tests/test_decision_engine.py services/JooyaCrawler/tests/test_worker_recrawl.py services/JooyaCrawler/tests/test_opensearch_indexer.py -q` اجرا شد و پاس شد.

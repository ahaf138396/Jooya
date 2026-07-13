# گزارش بازبینی Feature Contract پیشنهادی Jooya

> تاریخ بررسی: 2026-07-13 UTC  
> دامنه بررسی: کل مخزن فعلی شامل Crawler، Radar، OpenSearch Indexer، قرارداد داده، اسکیما/DDL و تست‌ها.  
> هدف: تعیین وضعیت هر خانواده Feature در سیستم موجود، سطح بلوغ، شکاف‌ها، و مسیر اضافه‌کردن Featureهای غایب.

## خلاصه مدیریتی

سیستم فعلی جویا یک هسته نسبتاً بالغ برای **خزش، استخراج متن، امتیازدهی کیفیت، تشخیص زبان فارسی، تشخیص اسپم پایه، dedup exact/near و ذخیره لینک‌های خروجی** دارد. معماری ذخیره‌سازی نیز از یک جداسازی مناسب بین `page_metadata` برای داده‌های hot-path و `page_metadata_analytics` برای سیگنال‌های پرنوسان استفاده می‌کند. با این حال Feature Contract پیشنهادی بسیار فراتر از پیاده‌سازی فعلی است و بخش‌های مهمی مثل **Feature Registry، Freshness کامل، Authority/Graph، Semantic، Query-time Ranking، User Signals و Evaluation** هنوز در سطح محصول/داده عملیاتی نشده‌اند.

### سطح بلوغ کلی بر اساس دسته

| دسته | وضعیت فعلی | سطح بلوغ | جمع‌بندی |
|---|---:|---:|---|
| Identity | جزئی تا متوسط | 2.5/5 | URL، canonical، source_id، hash متن/HTML و fingerprint نزدیک وجود دارد؛ normalized_url، canonical_group_id، schema_version و session identity نداریم. |
| Crawl | متوسط | 3/5 | frontier، priority، depth، status، fetched_at و خطاها وجود دارد؛ زمان‌بندی‌های ریز DNS/TLS/response و download metrics کامل نیست. |
| Freshness | ضعیف تا متوسط | 2/5 | fetched_at، recrawl scheduling و last_success_at در Radar وجود دارد؛ published_at/modified_at/change_rate/freshness_score نداریم. |
| HTML Structure | متوسط | 2.5/5 | title، meta_description، canonical و link extraction وجود دارد؛ heading_tree، schema.org، OG/Twitter و robots_meta ذخیره ساخت‌یافته نداریم. |
| Content | خوب | 3.5/5 | clean extracted text، length، word_count، longest_block، quality_confidence، extraction_method، boilerplate و ratios وجود دارد؛ summary/readability/sentence_count/paragraph_count ناقص است. |
| Language | متوسط | 3/5 | Persian ratio، token purity، script consistency و language_confidence وجود دارد؛ تفکیک فارسی/عربی/انگلیسی، ZWNJ، Finglish و MT detection نداریم. |
| Spam | متوسط | 3/5 | spam_score و spam_flags heuristic وجود دارد؛ hidden text، ad ratio، generated/clickbait probability جداگانه نداریم. |
| Link | متوسط | 2.5/5 | outbound link table با anchor و internal flag وجود دارد؛ inbound aggregation، nofollow/follow و anchor entropy نداریم. |
| Authority | تقریباً غایب | 1/5 | زیرساخت links زمینه آینده است؛ domain/page/source authority و trust score نداریم. |
| Duplicate | خوب | 3.5/5 | exact hash و near simhash و duplicate_of_page_id وجود دارد؛ group id/canonical confidence نداریم. |
| Semantic | غایب | 0.5/5 | تنها یادداشت آینده برای embedding در block ranker دیده می‌شود؛ topic/entity/embedding/intent نداریم. |
| Ranking | بسیار ابتدایی | 1/5 | indexer وجود دارد اما query-time scoring features مثل BM25 boostها و semantic similarity پیاده نشده‌اند. |
| User Signals | غایب | 0/5 | پس از لانچ باید افزوده شود. |
| Evaluation | غایب | 0/5 | relevance labels و metric pipeline نداریم. |
| Operational | متوسط | 2.5/5 | extractor_version، decision_version، index_name، retries و DLQ بخشی وجود دارد؛ feature_version/parser_version و indexing status per document کامل نیست. |

## شواهد معماری موجود

- مدل `CrawledPage` حداقل سند را با `id`، `url`، `status_code`، `title`، `content_preview` و `fetched_at` نگه می‌دارد.
- مدل `PageMetadata` برای هویت، canonical، extractor_version، hashها، simhash/fingerprint، domain/source و dedup طراحی شده است.
- مدل `PageMetadataAnalytics` برای کیفیت محتوا، زبان، اسپم، روش استخراج و metricهای text/link استفاده می‌شود.
- `OutboundLink` لینک‌های خروجی را با target_url، anchor_text و is_internal نگه می‌دارد.
- `quality_adapter` و `content_features` استخراج featureهای محتوایی و زبانی را انجام می‌دهند.
- `decision_engine` روی همین featureها content_score، spam_score، content_quality و gating تصمیم‌گیری می‌کند.
- Worker بعد از fetch/extract، hash متن، hash HTML، simhash، duplicate lookup، decision و persist به Mongo/Postgres را انجام می‌دهد.
- Radar مالک canonical queue/frontier است و فیلدهایی مثل source، priority، scheduled_for، status، depth و last_success_at را مدیریت می‌کند.
- OpenSearch indexer یک pipeline مستقل برای bulk indexing، retry، dead-letter و metrics دارد، اما Featureهای ranking-query را تولید نمی‌کند.

## بررسی تفصیلی ۱۵ دسته Feature Contract

### 1. Identity Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| document_id | موجود غیرمستقیم | متوسط | `CrawledPage.id` کلید داخلی است، اما document_id قراردادی/پایدار بین سیستم‌ها تعریف نشده است. |
| url | موجود | خوب | در `CrawledPage.url` unique/indexed است. |
| normalized_url | ناقص | ضعیف | url_utils canonicalization دارد، ولی normalized_url به‌عنوان feature ذخیره نمی‌شود. |
| canonical_url | موجود | خوب | از extractor گرفته و در metadata ذخیره می‌شود. |
| canonical_group_id | غایب | 0 | grouping canonical مستقل نداریم. |
| duplicate_group_id | غایب | 0 | فقط duplicate_of_page_id داریم؛ گروه dedup نداریم. |
| source_id | موجود | خوب | در metadata و frontier وجود دارد. |
| domain/subdomain/tld/url_depth/url_length/url_path/query_parameter_count | جزئی | ضعیف | domain ذخیره می‌شود؛ بقیه به‌صورت feature persisted ندارند. |
| hash_html/hash_text | موجود | خوب | SHA-256 متن canonical و HTML ذخیره می‌شود. |
| simhash | موجود با نام متفاوت | متوسط | `near_dup_fingerprint` hex ذخیره می‌شود؛ نام قراردادی simhash نیست. |
| crawl_session_id | غایب | 0 | مفهوم run/session پایدار نداریم. |
| extractor_version | موجود اما احتمالاً ناقص | متوسط | ستون هست، ولی مقداردهی به `quality_metrics.get("extractor_version")` وابسته است و در adapter مقدار صریح دیده نمی‌شود. |
| schema_version | غایب | 0 | نسخه قرارداد feature/document نداریم. |

**جمع‌بندی:** Identity برای MVP کافی است، اما برای contract رسمی باید یک `document_features_identity` یا ستون‌های تکمیلی در metadata اضافه شود. پیشنهاد: `document_id` پایدار را از `canonical_url || source_id` یا UUID جدا بسازید، `normalized_url` را در مرز ingestion تولید کنید، و `canonical_group`/`duplicate_group` را از رابطه duplicate فعلی مشتق و ذخیره کنید.

### 2. Crawl Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| fetched_at | موجود | خوب | در crawled_pages auto_now_add است. |
| crawl_started_at/crawl_finished_at | غایب/غیرپایدار | ضعیف | در log/worker ممکن است ضمنی باشد اما schema feature ندارد. |
| response_time/dns_time/tls_time/download_duration | غایب | 0 | timing ریز fetch ذخیره نمی‌شود. |
| redirect_count | نیازمند بررسی fetch layer | ضعیف | در مدل پایدار دیده نشد. |
| status_code | موجود | خوب | در CrawledPage و task outcome. |
| content_type/charset/compression/content_length/download_size | عمدتاً غایب | ضعیف | در storage اصلی دیده نشد. |
| crawl_depth | موجود در frontier/task | متوسط | Radar/frontier depth دارد. |
| crawl_priority | موجود | خوب | frontier priority دارد. |
| crawl_reason | جزئی | متوسط | task_kind و seed/discovery/recrawl در Radar وجود دارد، ولی feature مستقل crawl_reason نیست. |
| recrawl_count | غایب | ضعیف | error_count و recrawl scheduling هست، اما شمارنده موفق/کل recrawl per URL نیست. |

**مسیر اضافه‌کردن:** یک جدول/مدل `crawl_fetch_metrics` با `page_id/frontier_id`, timestamps، timings، bytes، headers normalized و redirect chain اضافه شود. Worker fetch result باید این داده‌ها را برگرداند و در همان transaction ذخیره کند.

### 3. Freshness Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| fetched_at | موجود | خوب | پایه freshness. |
| first_seen_at/last_seen_at | ناقص | ضعیف | created_at/updated_at در frontier ممکن است نقش مشابه داشته باشد، اما به‌عنوان page feature روشن نیست. |
| last_successful_crawl | موجود در Radar stats/frontier | متوسط | `last_success_at` برای source stats/frontier استفاده می‌شود، نه لزوماً page-level contract. |
| published_at/modified_at | غایب | 0 | از HTML/meta/schema/sitemap استخراج نمی‌شود. |
| age_in_days/freshness_score/update_frequency/change_rate | غایب | 0 | محاسبه نشده‌اند. |
| content_changed/content_change_percent | غایب مستقیم | ضعیف | hash_text تغییر را ممکن می‌کند، اما snapshot/history و percent نداریم. |

**مسیر اضافه‌کردن:** ذخیره نسخه‌های crawl per URL یا حداقل `previous_hash_text`, `previous_text_length`, `last_changed_at`، سپس محاسبه delta. برای `published_at/modified_at` استخراج از meta tags، JSON-LD، sitemap lastmod و HTTP Last-Modified لازم است.

### 4. HTML Structure Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| title/title_length | موجود | خوب | title ذخیره می‌شود؛ title_length در quality metrics محاسبه اما در analytics ذخیره نشده است. |
| meta_description/meta_description_length | جزئی | متوسط | extractor دارد؛ طول محاسبه می‌شود، اما متن meta_description در مدل پایدار Postgres دیده نمی‌شود. |
| h1/h2_count/h3_count/heading_tree | غایب | 0 | استخراج ساختاری heading ذخیره نمی‌شود. |
| canonical_tag | موجود به شکل canonical_url/has_canonical | متوسط | canonical URL ذخیره است. |
| robots_meta/viewport | غایب | 0 | ذخیره نشده است. |
| structured_data_exists/schema_org_types | غایب | 0 | JSON-LD/microdata استخراج نمی‌شود. |
| og_title/og_description/twitter_card | غایب | 0 | social metadata نداریم. |

**مسیر اضافه‌کردن:** در `html_extractor` یک `HtmlStructureFeatures` dataclass اضافه شود و metadataهای head، headings، JSON-LD types و OG/Twitter در یک JSONB analytics یا table جدا ذخیره شود.

### 5. Content Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| clean_text | موجود | خوب | `extract_result.text` در Mongo parsed text و content_preview ذخیره می‌شود. |
| raw_text | جزئی | متوسط | HTML خام در Mongo ذخیره می‌شود؛ raw visible text جدا ذخیره نیست. |
| summary/excerpt | جزئی | ضعیف | content_preview هست، اما summary واقعی نیست. |
| html_length/text_length/word_count/longest_block | موجود | خوب | محاسبه و analytics ذخیره می‌شود. |
| sentence_count/paragraph_count/average_sentence_length | جزئی/غایب | ضعیف | sentence kept/total در extractor هست، اما contract پایدار نیست. |
| content_score/content_quality/quality_confidence | موجود | خوب | decision و analytics ذخیره می‌شوند. |
| extraction_confidence/extraction_method | موجود جزئی | متوسط | quality_confidence و method ذخیره می‌شود؛ جزئیات confidence top/gap ذخیره نمی‌شود. |
| boilerplate_ratio | موجود | متوسط | ستون analytics دارد، ولی مقداردهی وابسته به metrics فعلی است. |
| unique_word_ratio/repetition_penalty | موجود | خوب | محاسبه و ذخیره می‌شود. |
| lexical_diversity/vocabulary_size/stopword_ratio | غایب | 0 | unique ratio جایگزین ناقص است. |
| readability_score/average_word_length/punctuation_ratio | غایب | 0 | محاسبه نشده‌اند. |

**مسیر اضافه‌کردن:** توسعه `content_features.py` برای sentence/paragraph/readability/lexical و افزودن ستون‌ها یا JSONB `content_feature_payload`.

### 6. Language Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| primary_language | جزئی | ضعیف | `language` ستون دارد اما در مسیر فعلی مقداردهی مشخص نیست؛ `is_persian` محاسبه می‌شود. |
| language_confidence | موجود | خوب | براساس persian_char_ratio، token_purity، script_consistency. |
| persian_ratio | موجود با نام persian_char_ratio | متوسط | محاسبه می‌شود اما در analytics فقط confidence/purity/consistency ذخیره می‌شود، خود ratio ذخیره نشده است. |
| english_ratio/arabic_ratio/mixed_language | غایب | 0 | تفکیک نداریم. |
| script_consistency/token_purity | موجود | خوب | ذخیره می‌شود. |
| normalized_text | جزئی | ضعیف | canonicalization برای dedup هست، اما normalized_text ذخیره نمی‌شود. |
| zwnj_ratio/emoji_ratio | غایب | 0 | محاسبه نشده است. |

**مسیر اضافه‌کردن:** یک ماژول Persian NLP بسازید که نسبت حروف فارسی/عربی/لاتین، ZWNJ، اعراب، emoji، Finglish و کیفیت normalization را برگرداند؛ سپس در analytics ذخیره شود.

### 7. Spam Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| spam_score/spam_flags | موجود | خوب | decision_engine محاسبه و ذخیره می‌کند. |
| keyword_stuffing_score | جزئی | متوسط | از repetition_penalty و unique_word_ratio در spam_score استفاده می‌شود ولی score جدا ندارد. |
| link_spam_score | جزئی | متوسط | link_density/li_link_ratio اثر دارد؛ score جدا ندارد. |
| hidden_text_score | غایب | 0 | DOM hidden content جدا محاسبه نمی‌شود. |
| advertisement_ratio | غایب | 0 | ad detection نداریم. |
| duplicate_spam_score | جزئی | ضعیف | duplicate flag وجود دارد، اما spam score جدا نیست. |
| generated_content_probability/clickbait_probability | غایب | 0 | مدل/heuristic جدا ندارد. |

**مسیر اضافه‌کردن:** spam را به چند زیر-score مستقل تبدیل کنید و در analytics JSON/columns ذخیره کنید؛ سپس decision_engine از ترکیب weighted استفاده کند.

### 8. Link Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| outgoing_links | موجود | خوب | `outbound_links` ذخیره می‌کند. |
| outgoing_internal/outgoing_external | موجود جزئی | خوب | `is_internal` دارد؛ aggregate count جدا ذخیره نمی‌شود. |
| outgoing_nofollow/outgoing_follow | غایب | 0 | rel attribute ذخیره نمی‌شود. |
| inbound_links/internal_inbound/external_inbound | غایب عملیاتی | 0 | از outbound graph قابل محاسبه است، اما materialized نیست. |
| anchor_texts | موجود جزئی | متوسط | anchor_text per edge ذخیره می‌شود. |
| anchor_frequency/anchor_quality/anchor_entropy | غایب | 0 | aggregate نداریم. |

**مسیر اضافه‌کردن:** rel/nofollow و source/target domain را در OutboundLink اضافه کنید؛ job گراف برای materialize کردن inbound counts و anchor stats بسازید.

### 9. Authority Features

تقریباً غایب است. تنها زیرساخت اولیه، جدول لینک‌های خروجی و comment مربوط به PageRank است. `domain_authority`, `page_authority`, `source_authority`, `trust_score`, `reputation_score`, `domain_age`, `historical_quality_average`, `spam_history`, `crawl_success_rate` به‌صورت feature پایدار وجود ندارند.

**مسیر اضافه‌کردن:**
1. `source_quality_daily` برای میانگین کیفیت/اسپم/موفقیت crawl per source/domain.
2. `web_graph_scores` برای PageRank/HostRank/community/hub/authority.
3. `source_authority` از ترکیب success_rate، historical_quality، spam_history و curated source category.

### 10. Duplicate Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| is_exact_duplicate/is_near_duplicate | موجود | خوب | در metadata ذخیره می‌شود. |
| duplicate_score | جزئی | متوسط | near_dup_score ذخیره می‌شود؛ exact score ندارد. |
| duplicate_source | جزئی | ضعیف | duplicate_of_page_id هست اما source دلیل/نوع کامل نیست. |
| duplicate_group | غایب | 0 | گروه dedup نداریم. |
| canonical_confidence | غایب | 0 | confidence canonicalization محاسبه نمی‌شود. |

**مسیر اضافه‌کردن:** ایجاد `duplicate_groups` و `duplicate_group_members`، انتخاب canonical representative، و محاسبه canonical_confidence با signals: canonical tag، hash equality، simhash score، source authority و freshness.

### 11. Semantic Features

فعلاً در سطح product feature غایب است. هیچ `primary_topic`, `secondary_topics`, `topic_distribution`, entity extraction، title/content embedding، embedding_version یا intent flags در schema و pipeline دیده نشد. تنها اشاره آینده‌نگر در block_ranker وجود دارد که encoder/feature embedding بعداً قابل اتصال است.

**مسیر اضافه‌کردن:** pipeline async بعد از extraction: language-aware tokenizer، topic classifier، NER فارسی، embeddings با versioning، و ذخیره در OpenSearch/vector store.

### 12. Ranking Features

OpenSearch indexer وجود دارد، اما Featureهای `bm25_title`, `bm25_body`, `phrase_match`, `proximity_score`, `exact_match`, boosts و `semantic_similarity` query-time هستند و در کد فعلی به‌صورت scoring layer دیده نمی‌شوند. بنابراین سطح فعلی فقط زیرساخت indexing/retry است، نه ranking contract.

**مسیر اضافه‌کردن:** یک Search API/Ranker service تعریف شود که query analysis، retrieval، feature extraction query-time و re-rank را انجام دهد. Featureهای query-time نباید الزاماً در document table ذخیره شوند؛ بهتر است در feature registry با stage=`Ranking` ثبت شوند.

### 13. User Signals

غایب است. هیچ schema برای impressions/clicks/ctr/dwell/long-click/bounce/pogo/reformulation/save وجود ندارد.

**مسیر اضافه‌کردن:** event collection service با anonymous/session-safe IDs، جدول events append-only، aggregation روزانه per query-doc، و privacy controls.

### 14. Evaluation Features

غایب است. relevance labels، evaluator، judgment_date و metricهای ndcg/mrr/precision/recall وجود ندارند.

**مسیر اضافه‌کردن:** evaluation dataset schema، UI/API قضاوت، offline evaluator job و گزارش‌های run-to-run بسازید.

### 15. Operational Features

| Feature | وضعیت | سطح | توضیح |
|---|---|---:|---|
| processing_time | جزئی | متوسط | metrics prometheus برای batch/indexer و crawler وجود دارد؛ per document feature پایدار نیست. |
| parser_version | غایب | 0 | extractor_version هست ولی parser_version جدا نیست. |
| ml_model_version | غایب | 0 | ranker ML fallback هست، version پایدار ندارد. |
| feature_version | غایب | 0 | Feature Registry نداریم. |
| decision_version | موجود | خوب | در PageDecision استفاده می‌شود. |
| indexing_status/indexing_time | جزئی | ضعیف | indexer metrics/DLQ دارد اما per document status در DB نیست. |
| index_name | موجود در config | متوسط | config دارد، روی document ذخیره نمی‌شود. |
| shard | غایب | 0 | وابسته به OpenSearch است. |
| retry_count/last_error | موجود در frontier/indexer/DLQ | متوسط | crawl frontier error_count و indexer retry/DLQ وجود دارد؛ unified operational feature نیست. |

## Featureهای اضافه پیشنهادی کاربر

### Site Quality History
- `average_quality_last_30_days`: غایب؛ از `PageMetadataAnalytics.content_score` قابل aggregate است.
- `average_spam_last_30_days`: غایب؛ از `spam_score` قابل aggregate است.
- `crawl_stability`: غایب؛ از frontier success/failure/error_count قابل محاسبه است.
- `update_consistency`: غایب؛ نیازمند change history و recrawl cadence است.

### Temporal Signals
- `seasonal_content`, `evergreen_probability`, `trending_probability`: غایب؛ نیازمند time-series، query/click/news signals و classifier است.

### Graph Features
- `pagerank`, `hostrank`, `community_score`, `hub_score`, `authority_score`: غایب؛ اما `outbound_links` پایه graph را فراهم کرده است.

### Persian-specific
- نیم‌فاصله صحیح: غایب.
- نسبت حروف عربی به فارسی: غایب؛ persian_char_ratio کلی وجود دارد اما تفکیک عربی/فارسی ندارد.
- وجود اعراب: غایب.
- کیفیت نرمال‌سازی متن: غایب/ضمنی؛ dedup canonicalization دارد اما score ندارد.
- تشخیص فینگلیش: غایب.
- تشخیص محتوای ترجمه ماشینی: غایب.
- تشخیص محتوای کپی از سایت‌های فارسی: جزئی؛ exact/near duplicate در scope domain/source فعلی هست ولی cross-site Persian copy detection کامل نیست.

## ارزیابی ۲۰ Feature حیاتی MVP

| Feature حیاتی | وضعیت در سیستم | اولویت اقدام |
|---|---|---|
| document_id | موجود به‌شکل `id` داخلی | تعریف ID پایدار قراردادی |
| canonical_url | موجود | تکمیل normalized/canonical confidence |
| title | موجود | خوب |
| clean_text | موجود | خوب، اما full text در Mongo است نه Postgres |
| meta_description | استخراج می‌شود ولی ذخیره پایدار Postgres ناقص | ذخیره در metadata/analytics |
| published_at | غایب | بسیار بالا |
| modified_at | غایب | بسیار بالا |
| fetched_at | موجود | خوب |
| content_score | موجود | خوب |
| quality_confidence | موجود | خوب |
| spam_score | موجود | خوب |
| language_confidence | موجود | خوب |
| duplicate_group_id | غایب | بالا |
| page_kind | موجود با نام document_kind/page_kind/is_feed | نرمال‌سازی نام |
| source_authority | غایب | بالا برای ranking |
| domain_authority | غایب | بالا برای ranking |
| headings | غایب | متوسط/بالا |
| inbound_link_count | غایب | بالا برای authority |
| outbound_link_count | جزئی با link_count/outbound table | aggregate استاندارد لازم است |
| primary_topic | غایب | متوسط/بالا برای search quality |

## پیشنهاد Feature Registry

این بخش هنوز در سیستم وجود ندارد و به نظر مهم‌ترین تصمیم معماری آینده است. پیشنهاد schema حداقلی:

```sql
CREATE TABLE feature_registry (
  id BIGSERIAL PRIMARY KEY,
  feature_name TEXT NOT NULL UNIQUE,
  feature_version TEXT NOT NULL,
  description TEXT NOT NULL,
  data_type TEXT NOT NULL,
  unit TEXT,
  computation_method TEXT NOT NULL,
  producer_service TEXT NOT NULL,
  usage_stage TEXT NOT NULL,
  status TEXT NOT NULL,
  introduced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  deprecated_at TIMESTAMPTZ,
  owner TEXT,
  source_table TEXT,
  source_column TEXT,
  validation_rule JSONB,
  pii_classification TEXT DEFAULT 'none'
);
```

و برای values، بسته به hot/cold بودن:

1. Featureهای hot و پرمصرف ranking/filtering: ستون typed در tableهای فعلی.
2. Featureهای آزمایشی و ML: `document_feature_values(document_id, feature_id, value_json, computed_at, producer_run_id)`.
3. Featureهای query-time: registry فقط metadata و محاسبه در Ranker.

## نقشه راه پیشنهادی

### فاز 1: تثبیت قرارداد MVP
1. تعریف `document_id` پایدار و `schema_version`.
2. افزودن `published_at`, `modified_at`, `first_seen_at`, `last_seen_at`.
3. ذخیره `meta_description`, `headings`, `normalized_url`, `url_depth`, `url_length`, `query_parameter_count`.
4. افزودن `duplicate_group_id` و `canonical_confidence`.
5. افزودن Feature Registry.

### فاز 2: کیفیت فارسی و Freshness
1. Persian NLP module برای ZWNJ، عربی/فارسی، اعراب، emoji، Finglish.
2. history/delta برای content_changed و change_percent.
3. update_frequency، freshness_score و evergreen_probability اولیه.

### فاز 3: Authority و Graph
1. تکمیل outbound edge attributes: rel/nofollow، target_domain، target_page_id resolved.
2. job inbound aggregation.
3. PageRank/HostRank offline.
4. source/domain authority از history کیفیت و graph.

### فاز 4: Search/Ranking/Evaluation
1. Search API و query-time feature extractor.
2. BM25/phrase/proximity/title/heading boosts.
3. embeddings و semantic rerank.
4. user signal logging.
5. evaluation labels و offline metrics.

## نتیجه نهایی

جویا اکنون برای crawler-quality MVP پایه‌های خوبی دارد: extraction، quality scoring، language confidence، spam heuristic، dedup و outbound graph seed. اما Feature Contract پیشنهادی برای تبدیل جویا به موتور جستجوی کامل نیازمند چهار ستون جدید است: **Feature Registry، Freshness/Temporal history، Authority/Graph pipeline، و Search Ranking/Evaluation stack**. بدون این چهار ستون، سیستم می‌تواند اسناد را خوب crawl و پاک‌سازی کند، ولی برای رتبه‌بندی قابل اتکا، یادگیری بلندمدت، و کنترل کیفیت فارسی در مقیاس بزرگ آماده کامل نیست.

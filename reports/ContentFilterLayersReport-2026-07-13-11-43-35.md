# گزارش دقیق انواع فیلتراسیون‌ها و لایه‌های فیلتر محتوا در JooyaCrawler

**تاریخ بررسی:** 2026-07-13 11:43:35 UTC  
**دامنه بررسی:** کدهای `services/JooyaCrawler/crawler`، تست‌های مرتبط، مدل‌های ذخیره‌سازی و پیکربندی کرالر.  
**هدف:** شناسایی مسیر کامل عبور URL/محتوا از فیلترها، کارکرد هر لایه، درصد تکمیل تقریبی، نقاط نوآوری و مستندات کدی.

---

## 1. جمع‌بندی مدیریتی

سیستم JooyaCrawler یک زنجیره چندلایه فیلتر محتوا دارد که از **قبل از دانلود** شروع می‌شود و تا **تصمیم نهایی indexability** ادامه پیدا می‌کند. مهم‌ترین لایه‌ها عبارتند از:

1. فیلتر لینک و URL داخلی/پسوندی.
2. robots.txt و سیاست fail-open/fail-closed/fail-retry.
3. سیاست دامنه، تأخیر crawl و backpressure.
4. فیلتر نوع سند، MIME sniffing، XML/feed/sitemap routing و محدودیت اندازه بدنه.
5. پاک‌سازی DOM و حذف نویز/boilerplate در استخراج HTML.
6. رتبه‌بندی بلوک‌های محتوایی با ensemble هیوریستیک/ML اختیاری.
7. فیلتر جمله‌ای نویز با ML اختیاری و fallback.
8. طبقه‌بندی feed/list/article.
9. فیلتراسیون کیفیت محتوا و امتیازدهی.
10. فیلتر زبان/خلوص فارسی.
11. فیلتر اسپم.
12. تشخیص تکراری دقیق و نزدیک.
13. تصمیم نهایی `skip_indexing` و persist در PostgreSQL/Mongo/metrics.

**ارزیابی کلی تکمیل:** حدود **78٪** برای یک سیستم production-grade داخلی. هسته rule-based، ذخیره‌سازی شواهد، metrics و تست‌های واحد خوب است؛ اما تکمیل نهایی به داده برچسب‌خورده، کالیبراسیون thresholdها، داشبورد عملیاتی دقیق‌تر، ارزیابی offline، مدل‌های ML فعال و explainability کاربرپسند نیاز دارد.

---

## 2. نقشه مسیر کلی فیلترها

```text
FrontierTask URL
  │
  ├─ 1) robots.txt allow/deny + fail policy
  │
  ├─ 2) DomainCrawlPolicy: next_allowed_at / min delay / daily limit
  │
  ├─ 3) HTTP fetch
  │     ├─ status != 200 → mark_done / retry error path
  │     ├─ Content-Length/raw body > MAX_DOWNLOAD_BYTES → skip body_too_large
  │     └─ Content-Type + body sniffing → html | sitemap_xml | feed_xml | unsupported_content
  │
  ├─ 4) XML/feed/sitemap path
  │     ├─ parse XML
  │     ├─ save parsed text/metadata
  │     └─ enqueue discovered URLs
  │
  └─ 5) HTML path
        ├─ domain profile + repeated block context
        ├─ DOM pruning/noise removal
        ├─ block scoring: heuristic or ML ensemble
        ├─ sentence filtering: rule or ML noise classifier
        ├─ quality features
        ├─ page_kind: article/list/feed
        ├─ exact duplicate SHA256 canonical text
        ├─ near duplicate SimHash
        ├─ decision engine: quality + language + spam + duplicate gates
        └─ persist: Mongo + PageMetadata + PageMetadataAnalytics + PageDecision
```

---

## 3. جدول لایه‌های فیلتراسیون و تکمیل تقریبی

| # | لایه | مسیر کد | کارکرد | خروجی/اثر | تکمیل تقریبی | نوآوری |
|---|---|---|---|---|---:|---|
| 1 | URL/link filter | `crawler/utils/filters.py` | حذف schemeهای غیر HTTP، لینک‌های مشکوک، فایل‌های static/binary، لینک خارجی | فقط لینک داخلی قابل crawl | 85٪ | متوسط؛ ساده اما موثر |
| 2 | robots filter | `crawler/utils/robots.py`, `worker.py` | رعایت robots.txt با cache و حالت ALLOW/DENY/RETRY | drop یا ادامه crawl | 82٪ | بله؛ fail-mode قابل ممیزی |
| 3 | domain policy/rate gate | `worker.py`, `domain_policy_repo.py` | رعایت `next_allowed_at`، تأخیر دامنه و محدودیت روزانه | reschedule/sleep | 75٪ | متوسط؛ ترکیب queue reschedule با policy |
| 4 | backpressure/adaptive throttle | `worker.py` | کنترل فشار بر اساس lag و p95 latency | sleep و کاهش target concurrency | 78٪ | بله؛ adaptive throttle سبک |
| 5 | fetch body/type filter | `worker.py` | محدودیت اندازه، MIME، HTML/XML/feed sniffing | skip unsupported/large یا route | 88٪ | بله؛ sniffing XML حتی با Content-Type غلط |
| 6 | sitemap/feed routing | `worker.py`, `xml_sitemap_parser.py`, `feed_detection.py` | جداکردن feed/sitemap از HTML و enqueue کشف‌شده‌ها | پردازش XML و عدم ورود به کیفیت HTML | 80٪ | بله؛ fallback کنترل‌شده برای URL hint غلط |
| 7 | DOM/noise pruning | `html_extractor.py`, `domain_profiles.py` | حذف script/style/nav/footer/header/aside/form و selectors دامنه‌ای | متن تمیزتر | 78٪ | بله؛ profile دامنه‌ای + fingerprints |
| 8 | block ranking | `html_extractor.py`, `block_ranker.py` | انتخاب بلوک‌های محتوایی با score هیوریستیک و ML اختیاری | متن main content | 72٪ | بله؛ ensemble heuristic/ML و backendهای چندگانه |
| 9 | sentence noise filter | `html_extractor.py`, `sentence_ranker.py` | حذف جمله‌های نویزی/تبلیغاتی با rule/ML | کاهش boilerplate جمله‌ای | 65٪ | بله؛ classifier سطح جمله با graceful fallback |
| 10 | page-kind classifier | `page_detector.py` | تشخیص article/list/feed | downgrade/drop list/feed | 70٪ | متوسط؛ rule-based شفاف |
| 11 | quality scoring | `quality_adapter.py`, `content_features.py`, `decision_engine.py` | word_count، longest_block، link density، repetition، meta و confidence | HIGH/MEDIUM/LOW + score | 76٪ | بله؛ استفاده از confidence استخراج در تصمیم |
| 12 | language/persian gate | `quality_adapter.py`, `decision_engine.py` | فارسی بودن، خلوص token، script consistency | downgrade یا skip | 74٪ | بله؛ ترکیب char/token/script |
| 13 | spam gate | `decision_engine.py` | keyword repetition، link-heavy، non-linguistic chars، URL spam | LOW و skip | 68٪ | متوسط؛ explainable flags |
| 14 | exact duplicate | `near_dedup.py`, `worker.py` | hash متن canonical با SHA256 | skip duplicate | 86٪ | استاندارد اما ضروری |
| 15 | near duplicate | `near_dedup.py`, `worker.py` | SimHash 64-bit با threshold پیش‌فرض 0.92 | skip near duplicate | 72٪ | بله؛ SimHash shingle-based سبک |
| 16 | persistence/explainability | `page_metadata_model.py`, `worker.py` | ذخیره decision، flags، scores، analytics | قابل audit و query | 82٪ | بله؛ split hot metadata/analytics |

---

## 4. جزئیات هر لایه

### 4.1 فیلتر لینک/URL داخلی

**مسیر:** `services/JooyaCrawler/crawler/utils/filters.py`

این لایه در مرحله استخراج لینک استفاده می‌شود و اجازه نمی‌دهد URLهای نامعتبر وارد frontier شوند. معیارها:

- فقط `http` و `https` مجاز است.
- `javascript:`, `mailto:`, `tel:` حذف می‌شوند.
- URL بدون `netloc` حذف می‌شود.
- پسوندهای binary/static مثل تصویر، ویدئو، PDF، archive، CSS و JS حذف می‌شوند.
- فقط همان دامنه پایه مجاز است؛ subdomain عمداً جدا در نظر گرفته شده است.

**درصد تکمیل:** حدود **85٪**.  
**کمبودها:** query spam، infinite calendar URLs، normalization/canonicalization پیش از enqueue و allowlist/denylist configurable هنوز کامل دیده نمی‌شود.  
**نوآوری:** بیشتر یک فیلتر کلاسیک و ساده است؛ نوآوری کم اما latency بسیار پایین دارد.

---

### 4.2 فیلتر robots.txt

**مسیرها:** `services/JooyaCrawler/crawler/utils/robots.py` و `services/JooyaCrawler/crawler/worker.py`

این لایه پیش از fetch اجرا می‌شود. ویژگی‌ها:

- cache سراسری LRU برای robots با TTL.
- پشتیبانی از حالت‌های `ALLOW`, `DENY`, `RETRY` برای خطای fetch/parse.
- `MISSING_ROBOTS` به عنوان allowed تفسیر می‌شود.
- در worker، deny باعث `mark_done` بدون fetch می‌شود.
- metrics جدا برای fail-open/fail-closed/robots skipped ثبت می‌شود.

**درصد تکمیل:** حدود **82٪**.  
**کمبودها:** persist شدن robots cache در DB، crawl-delay داخل robots، user-agent group diagnostics و سطح‌بندی per-domain هنوز کامل نیست.  
**نوآوری:** **fail-mode قابل تنظیم و قابل audit** نقطه مثبت است؛ سیستم هم hard safety و هم availability را پوشش می‌دهد.

---

### 4.3 فیلتر سیاست دامنه و rate gate

**مسیرها:** `services/JooyaCrawler/crawler/worker.py` و `services/JooyaCrawler/crawler/storage/postgres/domain_policy_repo.py`

پس از robots، worker سیاست دامنه را بارگذاری می‌کند و اگر `next_allowed_at` در آینده باشد، task را reschedule یا sleep می‌کند. پس از fetch موفق، policy با `register_successful_fetch` به‌روزرسانی می‌شود.

**درصد تکمیل:** حدود **75٪**.  
**کمبودها:** enforcement کامل daily limit، مشاهده‌پذیری علت reschedule، سیاست‌های خاص دامنه و read-after-write consistency در بار بالا نیاز به بررسی بیشتر دارند.  
**نوآوری:** ترکیب policy با queue reschedule به جای busy-wait یک طراحی خوب عملیاتی است.

---

### 4.4 Backpressure و adaptive throttle

**مسیر:** `services/JooyaCrawler/crawler/worker.py`

این لایه فیلتر محتوایی مستقیم نیست، اما فیلتر فشار سیستم است و تعیین می‌کند چه زمانی worker اجازه ادامه crawl داشته باشد. معیارها:

- lag soft/hard/failsafe از config.
- sleepهای متفاوت برای هر سطح.
- پنجره latency با p95/p99.
- کاهش یا افزایش `target_concurrency` بر اساس p95.

**درصد تکمیل:** حدود **78٪**.  
**کمبودها:** target concurrency فعلاً بیشتر در delay موثر است تا orchestration واقعی تعداد concurrent tasks؛ auto-tuning کامل cluster-level دیده نمی‌شود.  
**نوآوری:** استفاده از p95 latency به عنوان سیگنال خودتنظیم در worker سبک و مفید است.

---

### 4.5 فیلتر fetch، نوع سند و اندازه بدنه

**مسیر:** `services/JooyaCrawler/crawler/worker.py`

در `_fetch` این مراحل انجام می‌شود:

- status غیر 200 وارد مسیر خطا/mark_done می‌شود.
- اگر `Content-Length` یا طول `resp.content` از `MAX_DOWNLOAD_BYTES` بیشتر باشد، با `body_too_large` skip می‌شود.
- نوع سند ابتدا از `Content-Type` و URL تشخیص داده می‌شود.
- اگر MIME کافی نباشد، ابتدای body sniff می‌شود.
- XML/feed/sitemap حتی با header اشتباه شناسایی می‌شود.
- unsupported content با `unsupported_content` skip می‌شود.

**درصد تکمیل:** حدود **88٪**.  
**کمبودها:** streaming download برای قطع زودتر قبل از دریافت کامل body و charset/error handling عمیق‌تر می‌تواند اضافه شود.  
**نوآوری:** sniffing ساختاری XML/feed/sitemap در برابر Content-Type اشتباه سایت‌ها بسیار کاربردی است.

---

### 4.6 فیلتر feed/sitemap و مسیر XML

**مسیرها:** `worker.py`, `feed_detection.py`, `xml_sitemap_parser.py`

سیستم feed/sitemap را از مسیر HTML جدا می‌کند. اگر XML معتبر باشد:

- page خام ذخیره می‌شود.
- متن parsed و metadata XML ذخیره می‌شود.
- از sitemap index تا 200 لینک و از urlset/feed تا 500 URL enqueue می‌شود.
- اگر URL hint feed/sitemap داشته باشد ولی body XML معتبر نباشد، خطا log می‌شود و fallback به HTML parser انجام می‌شود.

**درصد تکمیل:** حدود **80٪**.  
**کمبودها:** canonical و priority/changefreq در sitemap، dedup URLهای XML، budget per source و تشخیص feedهای HTML-like می‌تواند تقویت شود.  
**نوآوری:** fallback هوشمند برای URLهای دارای feed hint اما body نامعتبر، جلوی drop اشتباه محتوا را می‌گیرد.

---

### 4.7 پاک‌سازی DOM، نویز و boilerplate

**مسیر:** `services/JooyaCrawler/crawler/parsing/html_extractor.py`

پاک‌سازی HTML شامل موارد زیر است:

- حذف تگ‌های نویزی مانند `script`, `style`, `noscript`, `nav`, `footer`, `header`, `aside`, `form`, `iframe`, `svg`, `path`.
- حذف lineهای junk مثل share/tags/related/source/author/copyright.
- حذف خطوط duplicate.
- keywordهای مثبت/منفی برای containerها.
- class/id/ARIA/data attribute signals.
- استفاده از domain profile و context fingerprint تکراری دامنه.

**درصد تکمیل:** حدود **78٪**.  
**کمبودها:** profileهای دامنه‌ای گسترده، ارزیابی regression روی سایت‌های واقعی و explain log قابل خروجی برای هر صفحه هنوز جای رشد دارد.  
**نوآوری:** ترکیب **domain profile + block fingerprints تکرارشونده** برای حذف boilerplate دامنه‌ای ایده ارزشمندی است.

---

### 4.8 رتبه‌بندی بلوک محتوا

**مسیرها:** `html_extractor.py`, `block_ranker.py`

بلوک‌های candidate (`article`, `main`, `section`, `div`) با featureهای متنوع امتیازدهی می‌شوند:

- طول متن، link ratio، punctuation density، heading presence.
- keywordهای مثبت/منفی، عمق DOM، sibling similarity.
- ARIA role، data hints، CTA ratio، repeated class count و noisy keyword hits.
- مدل ML اختیاری با backendهای logistic JSON، Torch و ONNX.
- ensemble وزن‌دار بین heuristic و ML با وزن پیش‌فرض config: heuristic=0.45 و ML=0.55.

**درصد تکمیل:** حدود **72٪**.  
**کمبودها:** config فعلی `use_ml_block_ranker: false` است؛ بنابراین بخش ML آماده است اما فعال نیست. همچنین مدل/داده برچسب‌خورده در repo دیده نشد.  
**نوآوری:** معماری backend چندگانه و ensemble قابل تنظیم، نوآوری مهم نسبت به parserهای صرفاً rule-based است.

---

### 4.9 فیلتر سطح جمله

**مسیرها:** `html_extractor.py`, `sentence_ranker.py`

پس از merge بلوک‌ها، جمله‌ها جدا می‌شوند. اگر مدل sentence ranker فعال و موجود باشد، هر جمله با featureهای زیر امتیاز noise می‌گیرد:

- link ratio.
- noisy word ratio.
- طول جمله.
- repetition ratio.

اگر probability نویز از threshold بالاتر باشد جمله حذف می‌شود. اگر مدل در دسترس نباشد، متن بدون فیلتر ML حفظ می‌شود و fallback ثبت می‌شود.

**درصد تکمیل:** حدود **65٪**.  
**کمبودها:** فعال‌سازی و مدل واقعی، evaluation و tuning threshold لازم است.  
**نوآوری:** فیلتر جمله‌ای بعد از انتخاب بلوک، یک لایه ظریف برای حذف تبلیغات/related/read-more داخل main content است.

---

### 4.10 طبقه‌بندی page kind: article/list/feed

**مسیر:** `services/JooyaCrawler/crawler/parsing/page_detector.py`

قواعد اصلی:

- feed_content_detected یا feed_hint → `feed`.
- برای list/category، حداقل 3 سیگنال از این موارد لازم است: word_count پایین، longest_block کوتاه، link_density بالا، ul_count زیاد، li_link_ratio بالا.
- در غیر این صورت `article`.

**درصد تکمیل:** حدود **70٪**.  
**کمبودها:** categoryهای محتوایی واقعی، liveblog، product pages، pagination و mixed pages تفکیک نشده‌اند.  
**نوآوری:** شفاف و explainable است؛ نوآوری متوسط.

---

### 4.11 کیفیت محتوا و امتیازدهی

**مسیرها:** `content_features.py`, `quality_adapter.py`, `decision_engine.py`

Featureها:

- text/html length و نسبت متن به HTML.
- word_count، unique_word_ratio، repetition_penalty.
- longest_block، short_word_ratio.
- link_density، list stats، title/meta length.
- extraction confidence شامل top1، gap top1/top2، variance و block count.
- ml fallback rate و extraction method.

Decision engine امتیاز 0 تا 100 می‌سازد. معیارهای سخت برای LOW:

- feed بودن.
- word_count کمتر از 80.
- longest_block کمتر از 120.
- link_density بیشتر از 0.7.
- repetition_penalty بیشتر از 0.75.

کیفیت HIGH اگر score ≥ 90 باشد، MEDIUM اگر score ≥ 22 و hard-low رخ نداده باشد، و LOW در غیر این صورت.

**درصد تکمیل:** حدود **76٪**.  
**کمبودها:** thresholdها تجربی‌اند و evidence از calibration dataset در repo وجود ندارد. کیفیت semantic، freshness، authoritativeness و factuality بررسی نمی‌شود.  
**نوآوری:** استفاده از **extraction confidence** برای downgrade کردن HIGH به MEDIUM اگر انتخاب بلوک نامطمئن باشد، طراحی خوبی است.

---

### 4.12 فیلتر زبان و خلوص فارسی

**مسیرها:** `quality_adapter.py`, `decision_engine.py`, `config.yaml`

سیگنال‌ها:

- `persian_char_ratio`: نسبت کاراکترهای فارسی/عربی.
- `language_token_purity`: درصد tokenهایی که حداقل 70٪ حروف فارسی دارند.
- `language_script_consistency`: غالب بودن یک script.
- `language_confidence`: ترکیب وزنی 0.5 char + 0.3 token + 0.2 script.
- حداقل پیش‌فرض config: `language_purity_min_confidence: 0.35`.
- policy پیش‌فرض: `downgrade`؛ حالت `skip` هم پشتیبانی می‌شود.

**درصد تکمیل:** حدود **74٪**.  
**کمبودها:** تشخیص زبان واقعی با مدل/langid، تمایز فارسی/عربی/اردو و handling صفحات bilingual هنوز کامل نیست.  
**نوآوری:** ترکیب char/token/script به جای اتکا به یک ratio ساده، برای فارسی practical و سبک است.

---

### 4.13 فیلتر اسپم

**مسیر:** `services/JooyaCrawler/crawler/decisions/decision_engine.py`

اسپم با score و flagهای explainable سنجیده می‌شود:

- `keyword_repetition_abuse`: repetition بالا یا unique ratio پایین.
- `anchor_to_body_ratio_high`: link density یا li_link_ratio بالا.
- `non_linguistic_char_ratio_high`: کاراکترهای غیرزبانی زیاد.
- `url_spam_pattern_abuse`: تکرار `/search`, `/tag/`, `/category/`, `/page/` یا queryهایی مثل `page=`, `sort=`, `filter=`, `utm_`.
- threshold: `SPAM_SCORE_THRESHOLD = 45`.
- flagهای بحرانی مثل repetition و URL abuse مستقیماً gate را trigger می‌کنند.

**درصد تکمیل:** حدود **68٪**.  
**کمبودها:** classifier یادگیری‌محور، domain reputation، template spam، affiliate patterns، cloaking و adversarial spam پوشش داده نشده‌اند.  
**نوآوری:** flags قابل توضیح و اتصال مستقیم به `skip_indexing` ارزش audit بالایی دارد.

---

### 4.14 تشخیص duplicate دقیق

**مسیرها:** `near_dedup.py`, `worker.py`

متن ابتدا canonicalize می‌شود: lowercase + استخراج tokenها + join. سپس SHA256 ساخته می‌شود. worker در همان دامنه و source به دنبال hash مشابه می‌گردد و duplicate را skip می‌کند. برای duplicate دقیق، متن parsed در Mongo خالی ذخیره می‌شود تا تکرار محتوایی حجم storage را زیاد نکند.

**درصد تکمیل:** حدود **86٪**.  
**کمبودها:** canonical URL cross-domain/source، نسخه‌بندی محتوا و نرمال‌سازی فارسی عمیق‌تر قابل بهبود است.  
**نوآوری:** استاندارد است اما integration با skip_indexing و ذخیره نکردن parsed text تکراری خوب است.

---

### 4.15 تشخیص near duplicate

**مسیرها:** `near_dedup.py`, `worker.py`, `config.yaml`

SimHash 64-bit با shingle سه‌تایی ساخته می‌شود. similarity برابر `1 - hamming_distance/64` است. threshold پیش‌فرض config برابر `0.92` است. worker تا پنجره اخیر کاندیداها را در همان دامنه/source بررسی می‌کند و بهترین match بالای threshold را duplicate نزدیک می‌داند.

**درصد تکمیل:** حدود **72٪**.  
**کمبودها:** indexing بهینه Hamming buckets، LSH، threshold per domain/content type و ارزیابی false positive/negative لازم است.  
**نوآوری:** SimHash سبک و سریع برای crawler عملیاتی مناسب است؛ implementation ساده و قابل توسعه است.

---

### 4.16 ذخیره‌سازی تصمیم، analytics و explainability

**مسیرها:** `page_metadata_model.py`, `worker.py`, `page_decision_model.py`

دو جدول اصلی وجود دارد:

- `PageMetadata`: اطلاعات hot path مثل canonical، hashها، duplicate fields، skip_indexing، feed flags و document kind.
- `PageMetadataAnalytics`: اطلاعات سنگین/volatile مثل html/text length، link count، quality score، language metrics، spam flags و extraction method.

این تفکیک باعث می‌شود recrawlها analytics را بدون فشار زیاد روی rowهای تصمیم/identity به‌روزرسانی کنند.

**درصد تکمیل:** حدود **82٪**.  
**کمبودها:** audit trail تاریخی تصمیم‌ها، نسخه‌بندی thresholdها و export گزارش per-page هنوز می‌تواند تقویت شود.  
**نوآوری:** split metadata/analytics برای مسیر داغ crawler طراحی بالغی است.

---

## 5. مسیرهای دقیق کد برای فیلترها

| مسیر | نقش |
|---|---|
| `services/JooyaCrawler/crawler/utils/filters.py` | فیلتر URL/link داخلی و پسوندهای ممنوع |
| `services/JooyaCrawler/crawler/utils/robots.py` | robots.txt، cache، fail mode |
| `services/JooyaCrawler/crawler/worker.py` | orchestrator اصلی همه gateها، fetch، routing، decision، persistence |
| `services/JooyaCrawler/crawler/parsing/feed_detection.py` | تشخیص feed از URL/MIME/body |
| `services/JooyaCrawler/crawler/parsing/page_detector.py` | article/list/feed classifier |
| `services/JooyaCrawler/crawler/parsing/html_extractor.py` | DOM pruning، block extraction، sentence filtering، signals |
| `services/JooyaCrawler/crawler/parsing/block_ranker.py` | backendهای ML/heuristic برای انتخاب بلوک |
| `services/JooyaCrawler/crawler/parsing/sentence_ranker.py` | مدل سبک فیلتر جمله نویزی |
| `services/JooyaCrawler/crawler/parsing/content_features.py` | featureهای متنی پایه |
| `services/JooyaCrawler/crawler/parsing/quality_adapter.py` | ترکیب featureهای extractor، زبان، confidence |
| `services/JooyaCrawler/crawler/decisions/decision_engine.py` | تصمیم نهایی کیفیت/زبان/اسپم/skip |
| `services/JooyaCrawler/crawler/parsing/near_dedup.py` | canonical hash و SimHash |
| `services/JooyaCrawler/crawler/storage/models/page_metadata_model.py` | schema ذخیره شواهد و flags |
| `services/JooyaCrawler/crawler/config/config.yaml` | thresholdها و modeهای مهم |

---

## 6. مستندات نوآوری‌های قابل استناد در همین کدbase

### 6.1 Ensemble extraction با fallback

کد extractor امکان ترکیب heuristic و ML را دارد، اما اگر ML در دسترس نباشد، به heuristic fallback می‌کند. این باعث می‌شود rollout مدل ML بدون ریسک توقف crawler انجام شود.

**شواهد:** config شامل `use_ml_block_ranker`, `ml_threshold`, `ensemble_heuristic_weight`, `ensemble_ml_weight`, backend و device preference است. همچنین `BlockRanker` از logistic JSON، Torch و ONNX پشتیبانی می‌کند.

### 6.2 Domain-aware boilerplate filtering

worker از Mongo fingerprintهای پرتکرار بلوک‌های دامنه را می‌خواند و به parser context می‌دهد. extractor هم fingerprints صفحه را برمی‌گرداند و worker آن‌ها را برای دامنه به‌روزرسانی می‌کند. این طراحی به مرور زمان boilerplateهای مختص دامنه را یاد می‌گیرد.

### 6.3 تصمیم‌گیری explainable

decision engine فقط یک score خام نمی‌دهد؛ بلکه `spam_flags`, `language_gate_triggered`, `spam_gate_triggered`, `page_kind`, `skip_indexing`, `decision_version` و امتیازها را ذخیره می‌کند. این برای audit و debugging بسیار مهم است.

### 6.4 Split hot metadata / volatile analytics

مدل ذخیره‌سازی `PageMetadata` را برای identity/dedup/routing نگه می‌دارد و `PageMetadataAnalytics` را برای quality/language/spam. این نوآوری معماری باعث کاهش write amplification روی مسیرهای query حساس می‌شود.

### 6.5 Feed/XML tolerant routing

سیستم فقط به header اعتماد نمی‌کند؛ head بدنه را sniff می‌کند و حتی اگر XML با Content-Type اشتباه برسد، مسیر XML را انتخاب می‌کند. اگر URL hint feed داشته باشد اما XML معتبر نباشد، به HTML parsing fallback می‌کند.

---

## 7. ارزیابی ریسک و شکاف‌ها

### ریسک‌های دقت

- thresholdهای کیفیت، اسپم و زبان عمدتاً heuristic هستند.
- ML در config پیش‌فرض خاموش است و مدل واقعی در repo مشاهده نشد.
- spam detection برای adversarial SEO کامل نیست.
- near duplicate بدون LSH/indexing مقیاس بزرگ ممکن است کند یا ناقص شود.

### ریسک‌های پوشش محتوا

- صفحات short-form اما ارزشمند ممکن است به دلیل `word_count < 80` یا `longest_block < 120` LOW شوند.
- صفحات bilingual ممکن است به دلیل language gate downgrade شوند.
- category/listهای مفید برای discovery ممکن است برای indexing drop شوند؛ البته برای crawl ممکن است همچنان لینک بدهند.

### ریسک‌های عملیاتی

- `MAX_DOWNLOAD_BYTES` بعد از دریافت `resp.content` هم بررسی می‌شود؛ streaming قطع زودهنگام بهتر است.
- robots cache فقط in-memory است.
- explainability per-page در DB هست، اما گزارش human-readable خودکار برای هر URL وجود ندارد.

---

## 8. پیشنهادهای اولویت‌دار برای تکمیل

### اولویت 1: کالیبراسیون و benchmark

- ساخت dataset برچسب‌خورده برای: article/list/feed/spam/duplicate/language.
- گزارش precision/recall/F1 برای هر gate.
- تنظیم thresholdهای `content_score`, `spam_score`, `near_dup_threshold`, language confidence.

### اولویت 2: فعال‌سازی کنترل‌شده ML

- اضافه کردن مدل logistic JSON کوچک برای block ranker و sentence ranker.
- rollout با shadow mode: ثبت خروجی ML بدون اثر روی decision.
- سپس فعال‌سازی per-domain یا per-source.

### اولویت 3: explainability و audit trail

- ذخیره decision reason list در `PageDecision` یا analytics.
- اضافه کردن endpoint/report per URL: چرا skip شد؟ کدام flag؟ کدام threshold؟
- نسخه‌بندی thresholdها همراه decision version.

### اولویت 4: بهبود duplicate در مقیاس

- LSH/bucket index برای SimHash.
- thresholdهای متفاوت برای خبر، مقاله بلند، category و feed.
- fuzzy canonical URL normalization.

### اولویت 5: فیلتر URL frontier عمیق‌تر

- query parameter normalization.
- حذف calendar/search infinite traps.
- deny/allow pattern per domain/source.

---

## 9. جمع‌بندی درصد تکمیل کلی

| بخش | تکمیل تقریبی |
|---|---:|
| فیلترهای pre-fetch | 82٪ |
| fetch/type/XML routing | 84٪ |
| extraction/noise filtering | 72٪ |
| quality/language/spam decision | 73٪ |
| duplicate detection | 79٪ |
| persistence/observability | 82٪ |
| ML readiness | 55٪ |
| calibration/evaluation | 45٪ |

**میانگین وزنی پیشنهادی:** حدود **78٪**.

تعبیر این عدد: سیستم از نظر طراحی و implementation پایه قوی است و برای crawl عملیاتی قابل استفاده است، اما برای ادعای کیفیت production-grade در scale بالا به کالیبراسیون داده‌محور، فعال‌سازی ML، گزارش‌پذیری علت تصمیم و بهبود near-duplicate/indexing نیاز دارد.

---

## 10. فرمان‌های بررسی اجراشده

```bash
find .. -name AGENTS.md -print
rg --files -g '!node_modules' -g '!vendor' -g '!dist' -g '!build'
rg -n "filter|quality|spam|dedup|canonical|robots|language|content|Decision|reject|score|threshold|blacklist|allow|deny" services/JooyaCrawler/crawler services/JooyaCrawler/tests core/configs/structure_only.sql
sed -n '1,260p' services/JooyaCrawler/crawler/utils/filters.py
sed -n '1,360p' services/JooyaCrawler/crawler/worker.py
sed -n '360,860p' services/JooyaCrawler/crawler/worker.py
sed -n '860,1320p' services/JooyaCrawler/crawler/worker.py
sed -n '1,320p' services/JooyaCrawler/crawler/parsing/html_extractor.py
sed -n '320,760p' services/JooyaCrawler/crawler/parsing/html_extractor.py
sed -n '1,240p' services/JooyaCrawler/crawler/config/config.yaml
sed -n '1,260p' services/JooyaCrawler/crawler/storage/models/page_metadata_model.py
sed -n '1,220p' services/JooyaCrawler/crawler/parsing/block_ranker.py
sed -n '1,180p' services/JooyaCrawler/crawler/parsing/sentence_ranker.py
```

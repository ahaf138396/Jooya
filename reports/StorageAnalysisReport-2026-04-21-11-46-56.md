# گزارش تحلیلی ذخیره‌سازی، دیتابیس‌ها و مدل‌ها

**تاریخ گزارش:** 2026-04-21  
**دامنه گزارش:** هر چیزی که به ذخیره‌سازی داده مرتبط است (Database, Models, Repositories, Persistence Flow, Retention)

---

## 1) نقشه کلی ذخیره‌سازی در برنامه

### 1.1 پایگاه‌داده‌ها و محل استفاده
- **PostgreSQL (هسته تراکنشی):**
  - جداول Radar: `sources`, `urls_frontier`, `robots_cache`, `source_stats`.
  - جداول Crawler (Tortoise): `crawled_pages`, `page_metadata`, `outbound_links`, `crawl_error_logs`, `domain_crawl_policy`, `page_decisions`.
- **MongoDB (ذخیره سندی محتوای خام/متنی):**
  - کالکشن `pages` برای HTML و متن parse شده (با gzip و truncate).
  - کالکشن `metadata` برای داده‌های کمکی مثل fingerprint دامنه.
- **OpenSearch (هدف ایندکس جستجو):**
  - زیرساخت در compose تعریف شده، اما سرویس `opensearch_indexer.py` فعلاً خالی است (pipe کامل persistence→indexing هنوز ناقص است).

### 1.2 لایه‌های ذخیره‌سازی
- **Radar API:** SQLAlchemy models + repositories (الگوی service/repository).
- **Crawler:** Tortoise ORM برای جداول تحلیلی + asyncpg مستقیم برای queue frontier + Motor برای Mongo.
- **UI:** storage محلی معنی‌دار ندارد؛ مصرف‌کننده API است و persistence اصلی سمت backend است.

---

## 2) PostgreSQL در Radar (API)

### 2.1 مدل‌ها و ظرفیت داده
- `Source`: تعریف منبع crawl (نوع، seed, sitemap, policy, priority, active).
- `UrlFrontier`: صف URLها با status lifecycle، task_kind، fail_count، error_category.
- `RobotsCache`: cache robots.txt به ازای host.
- `SourceStats`: تجمیع آمار منبع.

### 2.2 نقاط قوت طراحی
- وجود enumهای دقیق (`sourcekind`, `frontierstatus`, `taskkind`, `errorcategory`) باعث کنترل کیفی داده می‌شود.
- unique و index مناسب روی frontier (`url, source_id, task_kind`) برای جلوگیری از duplication.
- تفکیک repositoryها برای sources/frontier/robots/stats نگهداری کد را آسان کرده است.

### 2.3 مشکلات و ریسک‌ها
1. **الگوی commit ریزدانه**: بسیاری از عملیات repository در هر فراخوانی commit می‌کنند؛ در سناریو batch سربار IO بالا می‌رود.
2. **بدون migration workflow شفاف در کد repo**: ساختار modelها خوب است، اما orchestration migration رسمی (در این شاخه) به‌وضوح مستند نیست.
3. **عدم cache تنظیمات DB**: `get_settings()` cache نشده و در مسیرهای پرتکرار سربار اضافه ایجاد می‌کند.
4. **وابستگی strong به status-based upsert rules**: اگر downstream status جدید اضافه شود، logic conflict update نیازمند بازنگری دستی است.

### 2.4 پیشنهادهای بهبود
- اضافه‌کردن bulk operations (upsert batch/commit batch) در frontier و discovery.
- قراردادن unit-of-work سطح سرویس برای کاهش commitهای پشت‌سرهم.
- اضافه‌کردن migration policy صریح (Alembic pipeline + rollback strategy).
- مانیتورینگ شاخص‌های DB: deadlock, slow query, row churn روی `urls_frontier`.

---

## 3) PostgreSQL در Crawler (مدل‌ها و نوشتن داده)

### 3.1 مدل‌های اصلی
- `CrawledPage`: URL یکتا + status + title/preview + fetched_at.
- `PageMetadata`: لایه تحلیلی بسیار غنی (hashها، duplicate flags، language signals، کیفیت محتوا، canonical و ...).
- `OutboundLink`: گراف لینک‌های خروجی با unique `(source_page, target_url)`.
- `DomainCrawlPolicy`: سیاست ادب خزش دامنه (delay, daily_limit, next_allowed_at).
- `CrawlQueueCompatView`: مدل سازگاری read-only روی view قدیمی queue.

### 3.2 نقاط قوت طراحی
- جداسازی خوب داده خام صفحه (`CrawledPage`) از متادیتای تحلیلی (`PageMetadata`).
- وجود شاخص‌های متعدد روی فیلدهای تحلیل (hash/language/quality/dup/spam) برای تحلیل‌های بعدی.
- وجود مدل `DomainCrawlPolicy` باعث کنترل فشار crawl روی سایت‌ها می‌شود.

### 3.3 مشکلات و ریسک‌ها
1. **ریسک رشد schema بدون strategy آرشیو**: `PageMetadata` بسیار عریض است؛ با رشد crawl، هم storage و هم query complexity بالا می‌رود.
2. **احتمال write amplification**: به‌روزرسانی‌های زیاد روی metadata در چرخه پردازش ممکن است فشار write ایجاد کند.
3. **دوگانگی بالقوه queue**: وجود مدل سازگاری queue view در کنار frontier واقعی می‌تواند درک تیم از source of truth را مبهم کند.
4. **وابستگی crawler به آماده بودن enum/tableهای Radar**: preflight درست است، اما نبود fallback باعث توقف کامل سرویس در اختلال migration می‌شود.

### 3.4 پیشنهادهای بهبود
- تعریف retention policy برای داده‌های قدیمی (partitioning/TTL/archival).
- تفکیک `PageMetadata` به هسته ثابت + جدول ویژگی‌های پیشرفته (در صورت رشد شدید).
- افزودن read model جدا برای dashboard و analytics سنگین.
- تعریف واضح source of truth برای queue در مستندات معماری.

---

## 4) MongoDB در Crawler (ذخیره محتوای خام و متن)

### 4.1 رفتار فعلی
- اتصال با Motor و ساخت index یکتا روی `url`.
- ذخیره HTML با سقف اندازه (`max_html_bytes`) و فشرده‌سازی gzip برای payload بزرگ.
- ذخیره متن parse شده با threshold فشرده‌سازی و حداکثر حجم.
- ذخیره fingerprintهای دامنه در کالکشن metadata برای تحلیل near-dup / boilerplate.

### 4.2 نقاط قوت
- بهینه‌سازی خوب فضا با gzip برای HTML/text بزرگ.
- upsert بر اساس URL برای idempotency.
- وجود guardrail برای اسناد بسیار بزرگ (absurd limit) و truncate قبل از persist.

### 4.3 مشکلات و ریسک‌ها
1. **یک index حداقلی روی URL**: برای queryهای تحلیلی ثانویه (زمان، domain، quality flags) index strategy شفاف نیست.
2. **سازوکار retention در Mongo مشخص نیست**: رشد طولانی‌مدت مجموعه `pages` ممکن است هزینه storage/backup را بالا ببرد.
3. **schema flexibility بالا**: انعطاف Mongo مفید است اما بدون schema governance ممکن است تنوع سندی زیاد و ناسازگاری داده ایجاد کند.
4. **metadata fingerprint بدون lifecycle purge مشخص**: احتمال افزایش تدریجی داده‌های کم‌استفاده.

### 4.4 پیشنهادهای بهبود
- تعریف indexهای مکمل (مثلاً `fetched_at`, `status_code`, `text_length`) بر اساس pattern واقعی query.
- افزودن retention job (archive/delete) برای payload قدیمی یا کم‌ارزش.
- تعریف JSON schema validation در collection سطح Mongo (حداقل برای فیلدهای کلیدی).
- اندازه‌گیری نسبت hit/read برای تصمیم درباره cold storage.

---

## 5) جریان داده از کشف تا ذخیره

1. Radar URLها را در `urls_frontier` schedule می‌کند.
2. Crawler از frontier task می‌گیرد، fetch می‌کند، robots/policy را اعمال می‌کند.
3. HTML و text در Mongo ذخیره می‌شود.
4. متادیتای تحلیلی و لینک‌ها در PostgreSQL crawler ثبت می‌شود.
5. وضعیت frontier به `DONE/FAILED` برگردانده می‌شود و stats در Radar قابل تجمیع است.

**ارزیابی:** این pipeline از نظر separation-of-concerns خوب است، اما برای scale بالا باید روی batch commit، retention و contract governance سرمایه‌گذاری شود.

---

## 6) بررسی فایل ساختار DB (structure dump)

- فایل `core/configs/structure_only.sql` شامل dump حجیم کل cluster است و فقط schema سرویس‌ها را مینیمال جدا نکرده.
- برای نگهداری بهتر، پیشنهاد می‌شود یک schema-only dump تمیز و service-scoped داشته باشید (به‌ویژه برای review migration).

---

## 7) لیست باگ‌ها/ایرادهای ذخیره‌سازی با اولویت

### اولویت بالا
1. commitهای متعدد در مسیرهای batch (frontier/discovery) → افت performance.
2. نبود migration+rollback policy مستند و enforce شده.
3. نبود retention policy رسمی برای Mongo/Postgres metadata.

### اولویت متوسط
4. contract drift در بعضی مسیرهای API/UI که روی داده زمان‌بندی اثر می‌گذارد.
5. نبود caching برای settings و سربار تکراری ساخت config.
6. نبود شاخص‌های عملیاتی استاندارد DB در dashboardهای فعلی.

### اولویت پایین
7. نیاز به استانداردسازی naming بعضی فیلدهای متادیتا برای آینده ML/data warehouse.

---

## 8) جمع‌بندی اجرایی

- معماری ذخیره‌سازی فعلی برای MVP و رشد اولیه **مناسب** است.
- بلوغ مدل داده‌ها در Radar و Crawler **خوب** است.
- گلوگاه‌های مرحله بعدی:
  1) **کارایی نوشتن (batching + transaction strategy)**
  2) **حاکمیت داده (migration/schema contract)**
  3) **سیاست نگهداشت داده (retention/archival)**

اگر این سه محور پیاده‌سازی شوند، پایداری و هزینه نگهداری سیستم در scale بالاتر به شکل محسوسی بهتر می‌شود.

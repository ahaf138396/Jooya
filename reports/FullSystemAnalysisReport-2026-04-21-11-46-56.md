# گزارش تحلیلی کامل برنامه Jooya

**تاریخ گزارش:** 2026-04-21  
**دامنه تحلیل:**
1) خزنده (JooyaCrawler)  
2) رادار (Jooya Radar) شامل:
   - API
   - پنل کاربری (Radar UI)

---

## 1) بخش خزنده (JooyaCrawler)

### 1.1 قابلیت‌ها و توانمندی‌ها
- معماری **Async** با workerهای موازی و queue مبتنی بر PostgreSQL که توان مقیاس‌پذیری خوبی برای crawl همزمان می‌دهد.
- اتصال مستقیم به Frontier رادار از طریق `RadarQueueManager` با مدیریت وضعیت‌های صف (`SCHEDULED`, `IN_PROGRESS`, `DONE`, `FAILED`).
- ذخیره‌سازی HTML خام و متادیتا در MongoDB برای audit/replay و تحلیل‌های بعدی.
- پردازش چندلایه صفحه: استخراج محتوا، تشخیص نوع صفحه، تحلیل کیفیت محتوا، تشخیص duplicate/near-duplicate، تحلیل XML sitemap/feed.
- رعایت robots.txt (با policy قابل تنظیم fail-open/fail-closed) و ثبت دسته‌بندی خطاها.
- مانیتورینگ Prometheus و متریک‌های عملیاتی (latency، queue pending، نسبت ایندکس‌پذیری، duplicate ratio و ...).
- bootstrap اولیه از Sourceها و preflight اسکیمای DB قبل از شروع workerها (کاهش خطای startup).

### 1.2 مشکلات، ریسک‌ها و باگ‌های مشاهده‌شده
1. **ریسک تداخل پورت متریک‌ها**: سرویس خزنده متریک را ثابت روی پورت `8000` بالا می‌آورد؛ اگر همزمان سرویس دیگری روی همان پورت باشد deployment می‌شکند.
2. **Signal fallback ناقص برای SIGTERM**: در fallback غیر-async فقط `SIGINT` ثبت شده؛ در برخی محیط‌ها ممکن است shutdown graceful برای `SIGTERM` ناقص باشد.
3. **احتمال هزینه بالا در پردازش سنگین**: در حالت inference با process/thread pool، نبود backpressure دقیق در برخی سناریوهای high-throughput می‌تواند باعث نوسان latency شود.
4. **پارامترهای محیطی حساس بدون guardrail کامل**: مقادیر ناصحیح مثل pool size یا محدودیت دانلود عمدتاً warning می‌دهند و fallback می‌کنند، اما تست contract برای همه ترکیب‌ها کامل نیست.
5. **وابستگی زیاد به سلامت Radar schema**: هرچند preflight دارد، ولی اگر migration ناقص/تاخیردار باشد crawler کامل متوقف می‌شود (single-point startup gate).

### 1.3 فرصت‌های بهبود (پیشنهادهای اجرایی)
- اضافه کردن `METRICS_PORT` قابل تنظیم از env برای جلوگیری از conflict.
- تکمیل fallback سیگنال‌ها (پوشش `SIGTERM` در حالت fallback).
- افزودن adaptive backpressure بین dequeue و parse (مثلاً based on processing latency percentile).
- افزودن تست‌های integration برای failure-modeهای DB/Mongo/HTTP و chaos تست محدود.
- تعریف SLA داخلی برای queue lag و auto-throttle based on lag.

### 1.4 جمع‌بندی وضعیت خزنده
- از نظر معماری و بلوغ پردازش محتوا **قوی و قابل توسعه** است.
- مهم‌ترین نقاط ریسک فعلی: **operational tuning**، مدیریت منابع در load بالا، و resilience در startup/dependency ordering.

---

## 2) بخش رادار - API (Jooya Radar API)

### 2.1 قابلیت‌ها و توانمندی‌ها
- API مبتنی بر FastAPI با لایه‌بندی domain/service/repository.
- مدیریت کامل Sourceها (CRUD، فعال/غیرفعال، reschedule).
- discovery از sitemap و HTML + validate URL با robots.
- scheduler برای run-once، recrawl و budget کنترل‌شده.
- workers مستقل برای scheduler/robots/stats.
- تنظیمات متمرکز با Pydantic Settings و قابلیت CORS environment-driven.

### 2.2 مشکلات، ریسک‌ها و باگ‌های مشاهده‌شده
1. **ناسازگاری مستندات با پیاده‌سازی OpenAPI**: در برخی اسناد گفته شده OpenAPI غیرفعال است، اما در app مقدار `openapi_url` فعال است (`/openapi.json`).
2. **عدم cache شدن settings**: `get_settings()` هر بار instance جدید می‌سازد؛ در بار بالا می‌تواند سربار بی‌دلیل داشته باشد.
3. **دقت محدود discovery sitemap**: parse فعلی بر `loc` تمرکز دارد و recursion واقعی برای sitemap indexهای چندلایه در همان سرویس دیده نمی‌شود.
4. **refresh_sitemap API با commitهای متعدد**: برای هر URL یک upsert و commit انجام می‌شود؛ در batch بزرگ کارایی پایین می‌آورد.
5. **عدم وجود rate limiting / auth روی endpointهای مدیریتی**: برای محیط production سطح ریسک مدیریتی/امنیتی افزایش می‌یابد.
6. **force-recrawl contract نیمه‌شفاف**: API مقدار `{scheduled: count}` برمی‌گرداند ولی کلاینت UI در یک بخش آن را `void` فرض کرده است (عدم هم‌ترازی contract).

### 2.3 فرصت‌های بهبود (پیشنهادهای اجرایی)
- کش کردن settings با `@lru_cache` برای کاهش overhead.
- اضافه کردن bulk upsert در frontier repo برای مسیرهای discovery.
- اضافه کردن authN/authZ حداقلی (token-based) و rate limit endpointهای حساس.
- توسعه discovery برای recursion واقعی sitemap index + telemetry جزئی‌تر (coverage ratio).
- تعریف و enforce قرارداد OpenAPI واحد برای هماهنگی API/UI.

### 2.4 جمع‌بندی وضعیت API
- ساختار کد تمیز و قابل نگهداری است.
- بیشترین بهبود اثرگذار در کوتاه‌مدت: **performance batch operations** و **هماهنگ‌سازی دقیق contract با UI**.

---

## 3) بخش رادار - پنل کاربری (Jooya Radar UI)

### 3.1 قابلیت‌ها و توانمندی‌ها
- پنل React + TypeScript با صفحات عملیاتی کامل (Overview, Sources, Discovery, Frontier, Scheduler, Health).
- داشبورد شاخصی مناسب (health/ready، discovered/scheduled/failed، نمودارها).
- مدیریت Sourceها با فیلتر، جستجو، pagination، عملیات فعال/غیرفعال و reschedule.
- API client متمرکز و تمیز با مدیریت پایه URL برای dev/prod.

### 3.2 مشکلات، ریسک‌ها و باگ‌های مشاهده‌شده
1. **Source Detail ثابت روی `sourceId=1`**: صفحه detail فعلاً hardcoded است و routing واقعی/انتخاب منبع را منعکس نمی‌کند.
2. **ناهماهنگی نوع پاسخ force-recrawl**: در client به صورت `Promise<void>` تعریف شده، درحالی‌که backend payload بازمی‌گرداند.
3. **نمایش وضعیت Health قبل از check اولیه**: حالت null در کارت‌ها ظاهری نزدیک به unhealthy می‌گیرد (UX گیج‌کننده).
4. **Sorting در Sources ناقص**: کلیک header فقط key را عوض می‌کند و toggle جهت مرتب‌سازی (asc/desc) به شکل کامل پیاده نیست.
5. **مدیریت خطای JSON policy در فرم Source**: parse خطا به پیام عمومی می‌رسد؛ UX بهتر با validation inline لازم است.

### 3.3 فرصت‌های بهبود (پیشنهادهای اجرایی)
- مهاجرت navigation به router واقعی (React Router) و پاس‌دادن `sourceId` داینامیک.
- هم‌ترازسازی typeها با OpenAPI-generated types.
- افزودن empty/loading/skeleton state دقیق‌تر برای Health و charts.
- validation قوی‌تر فرم‌ها (zod/react-hook-form) و error messageهای فیلد-محور.
- افزودن E2E smoke برای جریان‌های critical (create source، refresh sitemap، run scheduler).

### 3.4 جمع‌بندی وضعیت پنل
- پنل از نظر پوشش عملیات، **نسبتاً کامل و usable** است.
- بیشترین اثر بهبود در کوتاه‌مدت: **رفع hardcode صفحه detail** و **یکسان‌سازی قرارداد type بین UI/API**.

---

## 4) تحلیل یکپارچه بین دو سرویس (Crawler ↔ Radar)

### نقاط قوت یکپارچه
- هماهنگی کلی statusها و چرخه frontier مناسب است.
- crawler و radar هر دو به مدل عملیاتی crawl-based lifecycle نزدیک هستند.
- وجود health/ready و stats worker، دید عملیاتی قابل‌قبول ایجاد می‌کند.

### شکاف‌های یکپارچه مهم
1. **Contract drift جزئی بین UI/API** (نمونه: force-recrawl).
2. **وابستگی شدید crawler به آماده‌بودن schema radar** بدون fallback عملیاتی پیشرفته.
3. **نبود observability سرتاسری trace-based** (cross-service correlation id).

### پیشنهادهای اولویت‌دار (Roadmap کوتاه)
- **اولویت 1:** همسان‌سازی کامل OpenAPI contract و تولید type خودکار UI.
- **اولویت 2:** batch operation در discovery/scheduler برای کاهش commitهای ریز.
- **اولویت 3:** افزوده‌شدن tracing (OpenTelemetry) و dashboard سرتاسری queue lag/throughput.
- **اولویت 4:** hardening امنیتی APIهای مدیریتی.

---

## 5) جمع‌بندی نهایی مدیریتی

- وضعیت فعلی سیستم: **مناسب برای MVP عملیاتی و رشد مرحله بعد**.
- بلوغ فنی: **خوب** در معماری و تفکیک لایه‌ها؛ **متوسط** در ریزه‌کاری‌های performance/security/contract governance.
- اگر هدف، scale production باشد، باید تمرکز بعدی روی این 3 محور باشد:
  1) Performance در عملیات batch و scheduling
  2) Governance قرارداد API/UI
  3) قابلیت اطمینان عملیاتی (resilience + observability + graceful degradation)


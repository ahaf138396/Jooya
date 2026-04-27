# گزارش جامع ممیزی گزارش‌های موجود در پوشه‌ها

- **JobName:** FoldersAudit
- **Date (UTC):** 2026-04-27
- **Time (UTC):** 12:13:59
- **هدف:** تهیه گزارش کامل، دقیق و موشکافانه از همه گزارش‌های موجود در پوشه‌های مرتبط
- **دامنه پوشه‌های بررسی‌شده:**
  1. `reports/`
  2. `services/jooya_radar/reports/`

---

## 1) خلاصه اجرایی

در این ممیزی، مجموعاً **18 فایل گزارش** بررسی شد. از این تعداد، **16 فایل** در پوشه اصلی `reports/` و **2 فایل** در `services/jooya_radar/reports/` قرار داشتند. از منظر یکپارچگی نام‌گذاری، بخشی از فایل‌ها با الگوی استاندارد `{JobName}Report-{Date}-{Time}.md` سازگار هستند، اما چند فایل قدیمی/تاریخی هنوز از الگوی متفاوت استفاده می‌کنند.

**نتیجه کلیدی:**
- پوشش موضوعی گزارش‌ها بسیار خوب است (Crawler, Radar API, Radar UI, Queue, Schema, Error Contract, Storage).
- کیفیت ساختاری اکثر گزارش‌ها مناسب و دارای بخش‌بندی فنی قابل اتکا است.
- **عدم یکنواختی در naming convention** و **پراکنده بودن بخشی از گزارش‌ها خارج از `reports/`** همچنان نقطه بهبود است.

---

## 2) آمار کمی و شاخص‌های کیفیت

- تعداد کل گزارش‌ها: **18**
- تعداد گزارش‌ها در `reports/`: **16**
- تعداد گزارش‌ها در `services/jooya_radar/reports/`: **2**
- گزارش‌های کاملاً منطبق با الگوی نام‌گذاری جدید: **8**
- گزارش‌های نامنطبق (نیازمند rename): **10**

### توزیع زبانی
- فارسی: غالب در گزارش‌های تحلیلی/عملیاتی
- انگلیسی: غالب در گزارش‌های migration/type-sync/policy
- وضعیت: قابل قبول، اما برای یکدستی سازمانی بهتر است روی یک استاندارد (یا bilingual template) تثبیت شود.

### پوشش موضوعی
- زیرساخت و ذخیره‌سازی: خوب
- قرارداد API و خطا: خوب
- هم‌ترازی قرارداد Crawler ↔ Radar: خوب
- UI/Type Sync: خوب
- گزارش‌های policy و راهنما: خوب

---

## 3) موجودی کامل گزارش‌ها (Inventory)

> ستون «وضعیت نام‌گذاری» بر مبنای الگوی `{JobName}Report-{Date}-{Time}.md` ارزیابی شده است.

| ردیف | مسیر فایل | موضوع اصلی | وضعیت نام‌گذاری |
|---|---|---|---|
| 1 | `reports/ClientSchemaMigrationReport-2026-04-27-11-25-20.md` | مهاجرت schema کلاینت UI | ✅ منطبق |
| 2 | `reports/EnumSyncReport-2026-04-27-11-33-27.md` | همگام‌سازی enum بین قرارداد/ران‌تایم | ✅ منطبق |
| 3 | `reports/FrontierBulkUpsertReport-2026-04-27-12-00-52.md` | بازطراحی bulk upsert frontier | ✅ منطبق |
| 4 | `reports/FullReport-2026-04-21.md` | تحلیل جامع کل برنامه | ❌ نامنطبق (فاقد Time) |
| 5 | `reports/HealthStatusHelperReport-2026-04-27-11-44-27.md` | بهبود helper وضعیت سلامت | ✅ منطبق |
| 6 | `reports/JooyaCrawler-report.md` | تغییرات اتصال Crawler به Radar | ❌ نامنطبق |
| 7 | `reports/QueueSoTReport-2026-04-27-11-41-54.md` | Source of Truth و commit strategy | ✅ منطبق |
| 8 | `reports/RadarTypeRefactorReport-2026-04-27-11-16-26.md` | بازآرایی type در Radar UI | ✅ منطبق |
| 9 | `reports/RadarUiTypeSyncReport-2026-04-27-11-09.md` | sync نوع‌ها با OpenAPI | ❌ نامنطبق (Time کوتاه) |
| 10 | `reports/SchedulerRoutesUoWReport-2026-04-27-1210.md` | migration مسیرهای scheduler به UoW | ❌ نامنطبق (فرمت Time) |
| 11 | `reports/SourcesPageEditConstraintsReport-2026-04-27-114954.md` | محدودسازی فرم و قیود PATCH | ❌ نامنطبق (فرمت Time) |
| 12 | `reports/StorageReport-2026-04-21.md` | تحلیل ذخیره‌سازی و مدل‌ها | ❌ نامنطبق (فاقد Time) |
| 13 | `reports/api_error_events_retention_policy.md` | policy نگهداری رویدادهای خطا | ❌ نامنطبق |
| 14 | `reports/jooya_radar-report.md` | گزارش فنی کامل سرویس Radar | ❌ نامنطبق |
| 15 | `reports/radar_error_response_report.md` | قرارداد ErrorResponse | ❌ نامنطبق |
| 16 | `reports/trace_id_middleware_report.md` | پیاده‌سازی Trace ID middleware | ❌ نامنطبق |
| 17 | `services/jooya_radar/reports/RESPONSE_MODEL_ACTIVITY_REPORT.md` | فعالیت مدل‌های پاسخ | ❌ نامنطبق + خارج از پوشه reports |
| 18 | `services/jooya_radar/reports/RESPONSE_MODEL_GUIDE.md` | راهنمای مدل‌های پاسخ | ❌ نامنطبق + خارج از پوشه reports |

---

## 4) جمع‌بندی محتوایی هر گزارش (به‌صورت دقیق و فشرده)

1. **ClientSchemaMigrationReport**: هم‌ترازسازی امضاهای client با OpenAPI، حذف fallback قدیمی و اضافه شدن contract checks.
2. **EnumSyncReport**: استخراج enum مشترک برای همگرایی قرارداد Crawler/Radar و کاهش drift در statusها.
3. **FrontierBulkUpsertReport**: بهبود عملکرد upsert با bulk SQL و کاهش executeهای ریزدانه، همراه با به‌روزرسانی تست.
4. **FullReport**: تحلیل 360 درجه از Crawler + Radar API + Radar UI + تعامل بین‌سرویسی.
5. **HealthStatusHelperReport**: تعریف/اصلاح helperهای health status و راستی‌آزمایی اثر بر مسیرهای سلامت.
6. **JooyaCrawler-report**: بازطراحی اتصال خزنده به frontier Radar و مدیریت کار async/worker.
7. **QueueSoTReport**: تثبیت Source of Truth و جلوگیری از commitهای خرد در مسیر صف/زمان‌بندی.
8. **RadarTypeRefactorReport**: بازآرایی typeهای UI برای کاهش ناسازگاری runtime/type-level.
9. **RadarUiTypeSyncReport**: همگام‌سازی typeهای UI با OpenAPI و ایجاد guard برای عدم واگرایی.
10. **SchedulerRoutesUoWReport**: انتقال مسیرهای scheduler به الگوی Unit of Work با ارزیابی ریسک commit.
11. **SourcesPageEditConstraintsReport**: محدودسازی فرم edit با قرارداد PATCH و بهبود UX خطا/اعتبارسنجی.
12. **StorageReport**: تحلیل معماری ماندگاری داده، DBهای مختلف، جریان ذخیره و اولویت‌بندی باگ‌های persistence.
13. **api_error_events_retention_policy**: سیاست retention برای رخدادهای خطای API با ملاحظات امنیت/حریم.
14. **jooya_radar-report**: گزارش فنی گسترده از لایه‌های اپلیکیشن، workerها و عملیات اجرایی.
15. **radar_error_response_report**: یکنواخت‌سازی ErrorResponse، پوشش responses و handler سراسری.
16. **trace_id_middleware_report**: تزریق trace_id به چرخه request/response و اتصال به error responses.
17. **RESPONSE_MODEL_ACTIVITY_REPORT**: لیست endpointهای اصلاح‌شده و وضعیت sync مدل‌های پاسخ.
18. **RESPONSE_MODEL_GUIDE**: راهنمای canonical برای قرارداد موفق/خطا، naming، و checklist پیش از merge.

---

## 5) عدم انطباق‌ها و ریسک‌ها

### 5.1 عدم انطباق نام‌گذاری
- وجود چندین فایل با suffixهای قدیمی (`-report`, `_report`, بدون timestamp یا زمان غیر استاندارد).
- اثر: سختی جست‌وجو، مرتب‌سازی زمانی ناقص، و کاهش قابلیت traceability.

### 5.2 پراکندگی مکان ذخیره گزارش‌ها
- دو فایل گزارش هنوز در `services/jooya_radar/reports/` هستند.
- اثر: شکست در اصل تمرکز گزارش‌ها در یک نقطه (`reports/`).

### 5.3 ناهمگنی قالب نوشتار
- برخی گزارش‌ها metadata قوی دارند، برخی فاقد Job/Date/Time استاندارد هستند.
- اثر: دشواری در audit خودکار و گزارش‌گیری تجمیعی.

---

## 6) پیشنهاد اجرایی دقیق (Action Plan)

1. **یکسان‌سازی نام همه گزارش‌ها** با الگوی:
   - `{JobName}Report-{Date}-{Time}.md`
   - نمونه زمان پیشنهادی: `HH-MM-SS` (UTC)
2. **انتقال همه گزارش‌ها به پوشه `reports/`** (بدون استثنا).
3. **تعریف template اجباری برای گزارش جدید** شامل:
   - Job Metadata
   - Scope
   - Changes
   - Validation (commands + outcomes)
   - Risks
   - Conclusion
4. **ایجاد lint ساده برای نام فایل گزارش** در CI (regex check).
5. **افزودن ایندکس گزارش‌ها** (`reports/ReportsIndex-YYYY-MM-DD-HH-MM-SS.md`) برای مرور سریع وضعیت‌ها.

---

## 7) نتیجه نهایی

با دقت بالا و بررسی ریزبینانه، مشخص شد بدنه گزارش‌های فنی پروژه از نظر **پوشش و کیفیت محتوایی قوی** است؛ اما برای بلوغ عملیاتی، لازم است **استاندارد نام‌گذاری** و **تمرکز مکانی گزارش‌ها در `reports/`** به شکل سخت‌گیرانه اعمال شود. این کار، قابلیت ردیابی، audit و نگهداشت مستندات را به‌صورت ملموس ارتقا می‌دهد.


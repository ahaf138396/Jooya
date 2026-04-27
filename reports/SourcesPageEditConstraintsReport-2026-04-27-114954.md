# SourcesPageEditConstraints Report

## تاریخ/زمان
- UTC: 2026-04-27 11:49:54

## دامنه تغییرات
- فایل هدف: `services/jooya_radar_ui/src/pages/SourcesPage.tsx`
- هدف: محدودسازی فرم Edit مطابق قرارداد PATCH (`SourceUpdate`) و شفاف‌سازی تجربه کاربری.

## اقدامات انجام‌شده
1. **غیرفعال‌سازی فیلدهای غیرقابل‌ویرایش در حالت Edit**
   - فیلد `kind` در حالت `editing !== null` با `disabled` غیرفعال شد.
   - فیلد `seed_url` در حالت `editing !== null` با `disabled` و `readOnly` غیرقابل‌ویرایش شد.
   - برای نمایش وضعیت غیرقابل‌ویرایش، کلاس‌های ظاهری `disabled:*` و پس‌زمینه ملایم (`bg-gray-50`) اضافه شد.

2. **ساخت صریح payload برای حالت Edit با نوع `SourceUpdate`**
   - import نوع `SourceUpdate` اضافه شد.
   - در `handleSubmit`، payload در مسیر Edit به‌صورت مجزا و با نوع `SourceUpdate` ساخته شد.
   - فیلدهای `kind` و `seed_url` از payload PATCH حذف شدند.
   - برای جلوگیری از JSON.parse تکراری، مقدار `parsedPolicy` یک بار محاسبه و در هر دو مسیر create/edit مصرف شد.

3. **شفاف‌سازی متن UI در حالت Edit**
   - پیام راهنمای واضح در مودال Edit اضافه شد:
     - «Kind و Seed URL فقط هنگام ایجاد قابل تنظیم هستند.»

4. **همراستاسازی با نیاز محصول/Backend**
   - در وضعیت فعلی، UI با schema فعلی `SourceUpdate` همراستا شده و ارسال PATCH محدود به فیلدهای مجاز است.
   - توسعه backend برای قابل‌ویرایش کردن `kind`/`seed_url` انجام نشد (خارج از دامنه این تسک).

## بررسی‌ها (Validation)
- اجرای build کامل UI:
  - `npm run build` در مسیر `services/jooya_radar_ui`
  - نتیجه: موفق
  - نکته: هشدار سایز باندل Vite (غیرمسدودکننده)

## ریسک/اثر
- **ریسک شکستن API PATCH** کاهش یافت چون payload اکنون دقیقاً همسو با `SourceUpdate` است.
- **ریسک ابهام UX** کاهش یافت چون پیام صریح به کاربر نمایش داده می‌شود.

## پیشنهاد ادامه (اختیاری)
- اگر محصول نیازمند ویرایش `kind`/`seed_url` است:
  1. توسعه schema `SourceUpdate` در OpenAPI.
  2. بروزرسانی endpoint PATCH در backend.
  3. regenerate typeها و بازگشت کنترل UI به editable برای آن دو فیلد.

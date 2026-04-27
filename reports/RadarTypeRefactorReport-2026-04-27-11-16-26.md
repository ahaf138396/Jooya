# Radar Type Refactor Report

## Job Metadata
- **Job Name:** RadarTypeRefactor
- **Date (UTC):** 2026-04-27
- **Time (UTC):** 11:16:26
- **Scope:** `services/jooya_radar_ui`

## Objectives
1. حذف لایه type دستی و اتصال کامل به خروجی generated.
2. تثبیت مسیر استاندارد `src/types/generated/` و بازطراحی index exports.
3. جایگزینی importهای مستقیم type دستی در `src/api/client.ts` و `src/pages/*`.
4. افزودن guardrail برای fail شدن check در صورت افزودن/استفاده مجدد از type دستی.

## Changes Applied

### 1) Manual Type Layer Removal
- فایل `src/types/radar.ts` حذف شد.
- قرارداد typeها اکنون به‌صورت مستقیم از `src/types/generated/` تامین می‌شود.

### 2) Standard Generated Type Entry Points
- فایل جدید `src/types/generated/index.ts` ایجاد شد تا aliasهای مصرفی UI را از `components["schemas"]` صادر کند.
- فایل `src/types/index.ts` ساده‌سازی شد و صرفا `export * from "./generated";` باقی ماند.

### 3) Consumer Import Migration
- در `src/api/client.ts` import typeها از `../types` به `../types/generated` تغییر کرد.
- در تمام فایل‌های `src/pages/*.tsx` import typeها از `../types` به `../types/generated` مهاجرت داده شد.

### 4) Guardrail / Check Enforcement
- اسکریپت جدید `check:manual-types` در `package.json` اضافه شد:
  - وجود فایل `src/types/radar.ts` را ممنوع می‌کند.
  - هر import از مسیر `types/radar` را با `rg` شناسایی کرده و check را fail می‌کند.
- `check:types` تقویت شد تا علاوه بر generation-drift، guardrail جدید را هم enforce کند.

## Validation Commands and Results
- `npm run check:manual-types` ✅ پاس شد.
- `npm run build` ✅ پاس شد (شامل `generate:types`, `tsc -b`, `vite build`).

## Risk and Compatibility Notes
- چون type aliases از خروجی openapi تولید می‌شوند، تغییرات آتی schema مستقیماً در UI surface منعکس می‌شود.
- check جدید از بازگشت manual type layer جلوگیری می‌کند.
- هشدار chunk-size در build مشاهده شد ولی blocking نیست.

## Follow-up Recommendation
- در CI اصلی پروژه، `npm run check:types` روی working tree clean اجرا شود تا drift تولید typeها همیشه enforce بماند.

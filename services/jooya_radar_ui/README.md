# Jooya Radar UI

A React + TypeScript admin dashboard for the Jooya Radar crawler service. The UI consumes the Radar FastAPI backend via relative
paths (e.g., `/api/radar/v1/...`) and uses Tailwind CSS for styling plus Recharts for charts.

## Prerequisites
- Node.js 18+ and npm
- Tailwind CSS (already configured in this repository)

## Getting Started
This repository now ships with a minimal Vite + React + Tailwind scaffold so you can clone and run it directly.

1. **Install dependencies:**
   ```bash
   npm install
   ```
2. **Run the dev server:**
   ```bash
   npm run dev -- --host
   ```
   Open the printed URL (typically `http://localhost:5173`). The dashboard will call the Radar backend at relative paths (same
origin).

To embed the UI into an existing Vite shell instead, copy the `src/` folder plus the root configs (`tailwind.config.cjs`,
`postcss.config.cjs`, `tsconfig.json`, `tsconfig.node.json`, and `vite.config.ts`).

## Env موردنیاز

| Variable | Required | توضیح |
| --- | --- | --- |
| `VITE_BASE_URL` | بله (در deploy) | آدرس Radar backend برای proxy یا فراخوانی API. در Compose برابر `http://radar:8000` است. |


## API type generation
برای همگام‌سازی typeهای TypeScript با contract بک‌اند:

```bash
npm run generate:types
```

- ورودی: `../../contracts/api/v1/openapi.json`
- خروجی: `src/types/generated/radar.ts`
- این مرحله به `npm run build` متصل است و قبل از build اجرا می‌شود.
- برای اعتبارسنجی CI/محلی از عدم drift بین contract و فایل generated از دستور زیر استفاده کنید:

```bash
npm run check:types
```

در صورت وجود اختلاف، command با خطا متوقف می‌شود تا فایل generated دوباره تولید و commit شود.

## Production build
```bash
npm run build
npm run preview
```
The build emits an optimized bundle in `dist/` and `npm run preview` serves it locally for smoke testing.

## Notes
- All API interactions target the Jooya Radar endpoints defined in `openapi.json` (e.g., `/api/radar/v1/sources`, `/api/radar/v1/healthz`).
- The `src/types/recharts.d.ts` shim quiets type errors for Recharts when using `verbatimModuleSyntax`.
- For routing, import the page components under `src/pages/` into your preferred router (e.g., React Router) and wrap them with
`AppLayout` from `src/layouts/AppLayout.tsx`.

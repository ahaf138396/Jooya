# UI Login + i18n Upgrade Report

## Scope
- Improved overall UI structure and visual quality in main shell.
- Reworked login UX from a cramped inline form to a dedicated card section.
- Added bilingual i18n layer (Persian/English) with runtime switching.
- Added RTL/LTR support based on selected locale.

## Detailed Changes
1. Introduced `src/i18n.tsx`
   - Added dictionary-based translation map for `fa` and `en`.
   - Added `I18nProvider` context with persisted locale in `localStorage` (`jooya_locale`).
   - Added automatic HTML `lang` and `dir` synchronization.
   - Added `useI18n()` hook for translation access.

2. Updated `src/main.tsx`
   - Wrapped root `<App />` with `<I18nProvider>`.

3. Updated `src/layouts/AppLayout.tsx`
   - Localized static texts (title, subtitle, nav labels, header labels, status).
   - Added locale switcher dropdown in header.
   - Enabled global direction (`dir`) on layout container.

4. Updated `src/App.tsx`
   - Replaced inline login row with elevated login panel (title + hint + aligned fields + clearer CTA).
   - Localized tabs and fallback texts.
   - Localized auth actions/errors.
   - Kept health page publicly accessible while requiring auth for private modules.
   - Ensured tab direction follows locale.

## Validation
- Executed TypeScript build for `jooya_radar_ui` to ensure no type regressions.
- Confirmed UI compiles with i18n additions and layout changes.

## Risks / Notes
- Existing page-level components still include hardcoded English content; shell-level i18n is complete, but full bilingual rollout for every page can be done in a second pass.
- Sidebar anchors currently navigate by URL (existing behavior); no routing paradigm was changed in this iteration.

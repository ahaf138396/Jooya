# Exhibition MVP Operator UI Report

- Workstream: EX-04 — Persian operator dashboard and report
- Date: 2026-12-01
- Repository: `ahaf138396/Jooya`
- Base: EX-03 branch `codex/ex-03-findings-scoring`
- Branch: `codex/ex-04-operator-ui`
- Related issue: [#105](https://github.com/ahaf138396/Jooya/issues/105)
- Status: Implemented; draft review pending

## Scope

Added a Persian-first operator view for starting a live website analysis, following run progress, reopening recent runs, reviewing scores, coverage, findings, and page evidence. English labels are available with the dashboard locale. The view consumes the Analysis Run API and requires the existing authenticated operator session.

The report can be printed or saved as PDF through the browser print dialog. Print styling uses A4 pages, RTL-friendly Persian fonts, hides operator controls, and expands page evidence. This version creates the PDF in the browser; it has no server-side PDF renderer.

## Changed files

- `services/jooya_radar_ui/src/pages/AnalysisPage.tsx` — live run form, polling, recent-run selection, results, findings, evidence, and localized report.
- `services/jooya_radar_ui/src/api/client.ts` — create, list, and fetch Analysis Run API calls.
- `services/jooya_radar_ui/src/App.tsx`, `src/i18n.tsx` — add the authenticated dashboard entry in Persian and English.
- `services/jooya_radar_ui/src/index.css` — Persian font fallback and A4 print layout.
- `services/jooya_radar_ui/contracts/api/v1/openapi.json`, `src/types/generated/radar.ts` — sync generated API definitions to the current backend contract.
- `reports/ExhibitionMVPScoringReport.md` — update remaining work after EX-04.

## Verification

| Check | Result |
|---|---|
| `tsc -b` | Passed |
| `vite build` | Passed; Vite reports the existing main JS chunk is over 500 kB |
| `git diff --check` | Passed |

No UI test script is defined in `package.json`. This workstream does not claim an end-to-end browser or deployed API rehearsal.

## Remaining work

- Real offline Demo Mode.
- Robots-policy integration and durable job recovery review.
- PostgreSQL migration application and end-to-end deployment rehearsal.
- Full suite baseline failures documented in EX-03.

## PDF behavior

The operator presses **Print or save as PDF** and chooses the browser's **Save as PDF** destination. The exported report contains the selected run, score breakdown, findings, page evidence, scoring rules version, and scope limitations.

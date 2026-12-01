# Exhibition MVP Offline Demo Report

- Workstream: EX-05 — Real precomputed Demo Mode
- Date: 2026-12-01
- Repository: `ahaf138396/Jooya`
- Base: EX-04 branch `codex/ex-04-operator-ui` at `799043d0da1b242056df3fdee8122e05f259ba20`
- Branch: `codex/ex-05-offline-demo`
- Related issue: [#107](https://github.com/ahaf138396/Jooya/issues/107)
- Status: Implemented; draft review pending

## Scope and implementation

- `GET /api/radar/v1/analysis-runs/demo` serves a checked-in snapshot. The handler never invokes URL validation, the crawler, or outbound HTTP.
- The snapshot stays marked `LIVE` on disk as provenance. The API response returns the same run and evidence with `mode=DEMO`.
- The operator can switch between Live and Demo. The Demo button calls only the local API route and labels the result exactly **«تحلیل از پیش انجام‌شده»**. The same dashboard and print-to-PDF view render either mode.
- Invalid, failed, or unscored fixtures are rejected instead of shown as valid demos.

## Real run provenance

The committed fixture `services/jooya_radar/radar/demo/demo_run.json` comes from a real invocation of the Analysis Run service against `https://www.mehrnews.com/`, stored first in a temporary SQLite database. The source run ID is `65393dc8-b47b-41d1-a6b1-8ee1e7d6c9ef`. It recorded 274 discovered URLs, attempted the enforced maximum of 10 pages, fetched 10 successfully, and recorded 0 page failures. The run is `PARTIAL` because the configured budget stopped further admission; it has a completion timestamp, evidence for each page, rule findings, deterministic scores, and coverage. Its overall score is 80.5 under `rules-v1`.

The fixture stores extracted metadata, headings, counts, links, findings, and scores. It does not store raw page bodies. Demo retrieval does not revisit the source website.

## Changed files

- `services/jooya_radar/radar/demo/demo_run.json` — real precomputed run snapshot.
- `services/jooya_radar/radar/domain/services/analysis_service.py` — validate and load the local demo snapshot without network access.
- `services/jooya_radar/radar/api/routes/analysis_runs.py` — add the offline demo endpoint.
- `services/jooya_radar/test/test_demo_mode.py` — assert the real snapshot and fail if outbound-fetch helpers run.
- `contracts/api/v1/openapi.json`, `services/jooya_radar_ui/contracts/api/v1/openapi.json`, `src/types/generated/radar.ts` — document the endpoint and regenerate types.
- `services/jooya_radar_ui/src/api/client.ts`, `src/pages/AnalysisPage.tsx` — add Live/Demo selection and Persian precomputed label.
- `reports/ExhibitionMVPScoringReport.md` — update remaining work.

## Verification

| Command/check | Result |
|---|---|
| `python -m pytest -q test/test_demo_mode.py test/test_analysis_service.py test/test_api_schema_contract.py` | 16 passed |
| `python -m pytest -q` | 95 passed, 3 failed |
| `tsc -b` | Passed |
| `vite build` | Passed; Vite reports the main JS chunk is over 500 kB |
| `git diff --check` | Passed |
| Live capture via temporary SQLite and the Analysis Run service | 10/10 pages fetched; 0 page failures; 274 URLs discovered; run completed as `PARTIAL` at the hard cap |

The same three full-suite failures are the existing baseline failures: two missing `core/configs/structure_only.sql` fixtures and one pre-existing robots-policy assertion mismatch. No Docker or deployment runtime rehearsal was performed. GitHub reported no CI statuses for EX-04.

## Risks and remaining work

- One prepared run is available; a second was optional in the instructions.
- The source website and snapshot may age. The demo remains an honest dated sample and does not claim a current crawl.
- The Live-to-Demo UI flow passed type checking and production build. An end-to-end browser session against a deployed API is still unverified.
- Deployment readiness, the production migration path, robots-policy integration, and exhibition fallback rehearsal remain open.

## PDF behavior

Both modes use the selected run snapshot and the existing browser **Print → Save as PDF** flow. The UI does not create a server-side PDF file.

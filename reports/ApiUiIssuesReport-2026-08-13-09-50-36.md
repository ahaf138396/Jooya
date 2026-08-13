# ApiUiIssuesReport

## Scope
- Reviewed the Radar API/UI integration paths with focus on runtime failures surfaced by generated OpenAPI drift, API error payload parsing, and user-triggered UI actions.
- Ran backend API tests and frontend production build to confirm current behavior.

## Findings

### 1. Generated OpenAPI client types were stale
- `npm run build` regenerated `src/types/generated/radar.ts` from `contracts/api/v1/openapi.json` and revealed that the committed generated types were missing auth endpoints and several schema/response definitions.
- Impact: UI/API contract checks could fail and TypeScript consumers would not have an accurate representation of the backend contract.
- Fix: kept the regenerated `radar.ts` output so the UI contract types match the current OpenAPI file.

### 2. UI error parsing did not handle FastAPI HTTPException detail objects
- The API commonly returns errors as `{ "detail": { "error_code": ..., "message": ... } }` when using `HTTPException(detail=...)`.
- The existing parser only handled top-level `message` or string `detail`, so users could see raw JSON rather than the actionable message.
- Fix: added recursive extraction for nested `message`/`detail` payloads while preserving raw-body fallback for non-JSON responses.

### 3. Scheduler UI actions had unhandled async failures and allowed duplicate submits
- `Run scheduler once` and `Force recrawl` awaited API calls without local try/catch handling.
- Failed requests could produce unhandled promise rejections and no clear UI error state.
- Buttons also stayed enabled during in-flight requests, allowing duplicate submissions.
- Fix: added action-level loading state, disabled controls while requests are active, and surfaced API errors in the page error area.

### 4. Sources table actions had unhandled async failures and duplicate-action risk
- Enable/disable and reschedule actions awaited API calls without try/catch handling.
- Failed requests could silently fail from the user's perspective and repeated clicks could enqueue duplicate operations.
- Fix: added per-source busy state, user-visible error messaging, success messaging, and disabled row actions during in-flight operations.

## Validation
- Frontend production build completed successfully after the fixes.
- Backend Radar API test suite completed successfully.
- A first attempted root-level npm command failed because the repository root has no `package.json`; the correct UI service directory command was then used.
- A first combined frontend/backend command failed because the backend pytest path was evaluated relative to the UI service directory; the correct root-level pytest command was then used.

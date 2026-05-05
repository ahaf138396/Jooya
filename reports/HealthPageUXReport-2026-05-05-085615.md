# HealthPage UX Update Report

## Metadata
- Job Name: HealthPageUX
- Timestamp (UTC): 2026-05-05 08:56:15
- Target File: `services/jooya_radar_ui/src/pages/HealthPage.tsx`

## Requested Changes
1. Run an initial check on component mount using `useEffect`.
2. Separate UX states with `initialLoading`, `checking`, `error`, `hasData`.
3. Show explicit empty state when no health check data has been received yet.
4. Preserve last valid data on error and show only an error banner.

## Implementation Details
- Added `useEffect` import and mounted `void check(true)` to trigger initial health check.
- Introduced `initialLoading` state to isolate first-load UX from manual refresh UX.
- Kept `checking` state exclusively for manual re-check interactions.
- Added `hasData` state and set it only after successful API response.
- Updated `check` signature to accept `isInitial` flag and route loading states accordingly.
- Error handling now only updates the `error` banner and does not clear `health`/`ready` values, preserving latest valid data.
- Added explicit Persian empty-state message:
  - `هنوز health check انجام نشده`
- Added initial loading message:
  - `در حال انجام health check اولیه…`
- Wrapped error in styled banner for clearer non-disruptive feedback.

## UX Outcome
- Initial load state is clearly distinguishable from refresh state.
- If first check fails and no valid data exists, user sees explicit empty state message.
- If refresh fails after successful check, existing cards remain stable and only error banner appears.

## Verification Checklist
- [x] `useEffect` mount check implemented.
- [x] Distinct states `initialLoading`, `checking`, `error`, `hasData` present.
- [x] Explicit empty state shown for no-data scenario.
- [x] Last valid data preserved on error.


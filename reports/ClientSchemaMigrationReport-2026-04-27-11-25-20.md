# Client Schema Migration Report

## Scope
- Updated Jooya Radar UI API client signatures to align with OpenAPI-generated schemas.
- Removed legacy source-list fallback parsing fields.
- Migrated UI consumers for operation endpoints to show `operation`, `status`, and `count`.
- Added compile-time contract checks against OpenAPI operation response types.

## Files Changed
- `services/jooya_radar_ui/src/api/client.ts`
- `services/jooya_radar_ui/src/api/client.contract-check.ts`
- `services/jooya_radar_ui/src/types/generated/index.ts`
- `services/jooya_radar_ui/src/pages/SourcesPage.tsx`
- `services/jooya_radar_ui/src/pages/SourceDetailPage.tsx`
- `services/jooya_radar_ui/src/pages/DiscoveryPage.tsx`
- `services/jooya_radar_ui/src/pages/SchedulerPage.tsx`
- `services/jooya_radar_ui/src/pages/HealthPage.tsx`
- `services/jooya_radar_ui/src/pages/OverviewPage.tsx`

## Validation
- Build succeeded: types generation + TypeScript compile + production build.
- Compile-time contract checks pass because `tsc` accepted `src/api/client.contract-check.ts` assertions.

## Risks/Notes
- Health/readiness UI now renders exact status strings from backend (e.g., `ok`) instead of derived booleans.
- Operation actions now display schema fields directly; if backend schema changes, type-check should fail at compile time.

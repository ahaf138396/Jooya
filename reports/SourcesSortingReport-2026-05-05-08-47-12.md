# Sources Sorting Report

## Summary
- Added a centralized sort-state helper to toggle `asc/desc` on repeated header clicks and apply per-column default direction for newly selected columns.
- Wired the `Priority` table header to sorting with visual direction indicator.
- Implemented stable sorting logic so rows with equal compared values preserve original order.
- Added unit tests for sort-state transitions and stable sorting behavior across multiple `sortKey/sortDirection` combinations.

## Files Changed
- `services/jooya_radar_ui/src/pages/SourcesPage.tsx`
- `services/jooya_radar_ui/src/pages/sourcesSorting.ts`
- `services/jooya_radar_ui/src/pages/sourcesSorting.test.ts`

## Validation
- Run UI test/logic test: `npm test` in `services/jooya_radar_ui`.
- Run type/build check: `npm run build` in `services/jooya_radar_ui`.

# Radar UI Type Sync Report

## Job Metadata
- Job: Radar UI OpenAPI Type Generation & Sync Guard
- Date: 2026-04-27
- Time (UTC): 11:09
- Repository: `/workspace/Jooya`

## Requested Scope
1. Add a generator devDependency in `services/jooya_radar_ui/package.json`.
2. Add a generation script that reads `contracts/api/v1/openapi.json` and writes `services/jooya_radar_ui/src/types/generated/radar.ts`.
3. Wire generation into build/check flow.
4. Document generation command in UI README.
5. Add CI check that fails when generated output is out-of-sync with the contract.

## Implemented Changes
- Added `openapi-typescript` as a UI `devDependency`.
- Added scripts:
  - `generate:types`: generates TypeScript types from the OpenAPI contract.
  - `check:types`: regenerates and fails on git diff for generated output.
- Updated `build` script to run generation before Vite build.
- Added `src/types/generated/radar.ts` as generated output target file.
- Updated CI workflow (`radar-ui-smoke-check.yml`) to:
  - trigger on contract changes,
  - run `npm run check:types` before smoke checks.
- Documented generation/check commands and paths in UI `README.md`.

## Validation Notes
- Attempted `npm install` in `services/jooya_radar_ui` after adding dependency.
- Installation failed due environment registry policy (`403 Forbidden` from `registry.npmjs.org`), so runtime verification of the new generator command was blocked in this environment.

## Risk & Follow-up
- In environments with npm registry access, run:
  - `npm install`
  - `npm run generate:types`
  - `npm run check:types`
- If `check:types` fails in CI, regenerate and commit `src/types/generated/radar.ts`.

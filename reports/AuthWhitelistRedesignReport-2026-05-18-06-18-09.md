# Auth Whitelist Redesign Report

## Scope
- Redesign auth defaults for `/api/radar/v1/**`.
- Replace `RADAR_ADMIN_PROTECTED_PATHS` with `AUTH_EXEMPT_PATHS`.
- Enforce authentication at router/app composition layer.
- Add role-based guard for sensitive scheduler/debug endpoints.

## Implemented Changes
1. `Settings` updated to introduce `AUTH_EXEMPT_PATHS` and resolver `resolved_auth_exempt_paths`.
2. `create_app` now builds a protected API router with `Depends(require_authenticated_user)` and includes all non-public route modules there.
3. Public routes (`health`, `auth`) remain directly mounted under `API_PREFIX`.
4. Added `api_auth_middleware` to enforce prefix-default auth for `/api/radar/v1/**` with explicit exemptions from config and built-ins (`/`, OpenAPI path, `/auth`).
5. Added reusable `require_role(role)` dependency and applied `require_role("admin")` to `scheduler` and `debug` routers.
6. Updated tests to pass JWT bearer headers where routes are now protected by default.

## Validation
- `pytest -q test/test_admin_auth_middleware.py test/test_scheduler_api_dependencies.py` passed.

## Notes
- Existing invalid-token response format remains normalized by global HTTP exception handler (e.g., `http_401`), while missing-header middleware path returns `unauthorized`.

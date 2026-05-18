# Auth Migration Report

## Scope
JWT-based authentication migration for Radar API including login/refresh/logout, dependency-based protection, and refresh token rotation storage model.

## Implemented Changes
1. Added JWT configuration options in settings:
   - JWT_SECRET_KEY
   - JWT_ALGORITHM
   - JWT_ACCESS_TTL_MINUTES
   - JWT_REFRESH_TTL_DAYS
   - JWT_ISSUER
   - JWT_AUDIENCE
   - JWT_REFRESH_ROTATION_ENABLED
   - JWT_REFRESH_REUSE_GRACE_SECONDS

2. Added new auth module:
   - `radar/api/auth/schemas.py`
   - `radar/api/auth/tokens.py`

3. Added auth endpoints:
   - POST `/api/radar/v1/auth/login`
   - POST `/api/radar/v1/auth/refresh`
   - POST `/api/radar/v1/auth/logout`

4. Migrated from string-comparison middleware auth to dependency-based auth:
   - Removed `admin_auth_middleware` from `main.py`.
   - Added `require_authenticated_user` dependency in `api/deps.py`.
   - Applied router-level dependencies for protected routes.

5. Added secure refresh-token persistence:
   - New DB model `RefreshToken` with hashed token storage (`token_hash`) and fields `jti`, `user_id`, `expires_at`, `revoked_at`.
   - New repository `RefreshTokensRepository`.
   - Added Alembic migration for `refresh_tokens` table.

6. Implemented refresh token rotation:
   - `/refresh` now revokes old refresh token and issues a new pair.
   - `/logout` revokes active refresh token by JTI.

## Verification Notes
- Verified basic test collection/import and settings tests.
- Scheduler dependency tests now fail with 401 due to new auth dependency requirements; expected behavioral change and tests need auth token fixture/update.

## Risks / Follow-up
- Current login validation still uses configured `RADAR_ADMIN_TOKEN` as credential source (no dedicated user/password table yet).
- `JWT_REFRESH_ROTATION_ENABLED` and `JWT_REFRESH_REUSE_GRACE_SECONDS` are currently configured but not fully used for alternate rotation policies.
- Existing tests for pre-auth behavior should be updated to include valid bearer tokens where routes are now protected.

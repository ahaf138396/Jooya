# Auth Profile Endpoints Implementation Report

## Scope
- Added new auth endpoints under `/auth` for current-user profile retrieval/update and password change.
- Added request/response schemas and validation rules.
- Added repository methods required for user lookup/uniqueness checks.
- Ensured audit logging is written for sensitive operations (success/failure).
- Ensured active refresh tokens are revoked on password change.

## Implemented Endpoints
1. `GET /auth/me`
   - Returns logged-in user identity and account flags.
2. `PATCH /auth/me`
   - Updates editable user fields (currently `username`) with uniqueness checks.
3. `POST /auth/change-password`
   - Accepts `current_password` and `new_password`.
   - Verifies current password and applies password complexity checks.
   - Revokes all active refresh tokens after successful password change.

## Validation & Security
- Username update:
  - Rejects blank username after trimming.
  - Rejects duplicates with `409 Username already exists`.
- Password change:
  - Requires non-empty current password.
  - New password min/max length + composition checks:
    - uppercase
    - lowercase
    - digit
    - special char
  - Rejects unchanged password.
  - Rejects wrong current password with audit trail.

## Audit Logging (`auth_audit_logs`)
- `profile_update`
  - success=true on successful update.
  - success=false + reason=`username_already_exists` on uniqueness failure.
- `change_password`
  - success=false + reason=`invalid_current_password` on wrong current password.
  - success=true on success.

## OpenAPI Reflection
- Added explicit request/response Pydantic models used in route decorators, so OpenAPI schema includes:
  - `AuthMeResponse`
  - `AuthMeUpdateRequest`
  - `ChangePasswordRequest`
  - `AuthStatusResponse`


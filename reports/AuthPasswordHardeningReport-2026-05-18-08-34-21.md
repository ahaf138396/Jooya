# Auth Password Hardening Report

## Scope
- Hardened password hashing and verification in `services/jooya_radar/radar/domain/services/auth_service.py`.
- Wired auto-rehash migration logic into login flow in `services/jooya_radar/radar/api/routes/auth.py`.
- Added focused unit tests for legacy/new hash verification and rehash paths.
- Updated auth middleware integration test fixture to use the new hashing flow.

## Key Changes
1. Replaced unsalted SHA-256 hashing with PBKDF2-HMAC-SHA256 using per-password random salt and high iteration count.
2. Introduced algorithm-tagged hash storage format (`pbkdf2_sha256$...`, `sha256$...`) to support algorithm detection.
3. Added compatibility for legacy SHA-256 hashes (both prefixed and raw digest forms).
4. Implemented automatic rehash on successful login when legacy hash is detected.
5. Ensured password change path continues using centralized `hash_password` routine.

## Validation
- Ran targeted tests for auth service and auth middleware.
- Result: all selected tests passed.

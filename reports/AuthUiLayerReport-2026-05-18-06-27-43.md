# Auth UI Layer Implementation Report

## Scope
Implemented an authentication layer in `jooya_radar_ui` to support login/refresh/logout token lifecycle, global Authorization header injection for private APIs, public/private API behavior separation, and predictable UI route visibility.

## Implemented Changes

### 1) Authentication lifecycle (login / refresh / logout)
- Added `src/api/auth.ts` as a dedicated auth state + token lifecycle module.
- Implemented:
  - `login(username, password)` -> calls `/api/radar/v1/auth/login`, receives `access_token` + `refresh_token`, stores both in client state.
  - `refreshAccessToken()` -> calls `/api/radar/v1/auth/refresh`, rotates tokens and updates client state.
  - `logout()` -> calls `/api/radar/v1/auth/logout` with refresh token (revoke on server), then clears local auth state.
  - `clearAuthState()` utility for fail-safe cleanup when refresh fails.

### 2) Access/refresh storage strategy
- Access token stored in memory (`accessTokenMemory`) to keep it short-lived client-side.
- Refresh token stored in browser localStorage (key: `jooya.refresh_token`) to survive page refresh and enable token renewal.
- Refresh token and access token both cleared on logout and on refresh failure.

### 3) API interceptor behavior for 401
- Updated `src/api/client.ts` request pipeline with private/public visibility distinction:
  - Default mode is `private`.
  - Private requests append `Authorization: Bearer <access_token>` if available.
  - On first `401`, a single refresh attempt is made.
  - If refresh succeeds, original request is retried exactly once.
  - If refresh fails, request falls through to normal error path.

### 4) Global Authorization header
- All private API calls now pass through `request(..., visibility="private")`.
- Header injection is centralized in `withAuthHeaders()`.
- Public APIs can opt-out explicitly.

### 5) Public vs private route/API separation
- In API layer:
  - `healthz()` and `readyz()` switched to public mode.
  - All other existing radar endpoints remain private by default.
- In UI navigation:
  - `Health` is public and always visible.
  - Other pages are treated as private and shown only after authentication.
  - App starts on `health` route by default for predictable unauthenticated UX.

### 6) Login/Logout UI flow
- Added in-app login form (username/password) when unauthenticated.
- Added logout button when authenticated.
- Login success sets authenticated state and routes to `overview`.
- Logout revokes refresh token server-side and routes back to `health`.

## Validation Notes
- TypeScript build passed.
- No backend API contract changes were made in this task.
- Behavior aligns with backend auth endpoints already present under `/api/radar/v1/auth/*`.

## Security Caveat
- Refresh token persistence uses localStorage due to current architecture constraints.
- For stronger browser security posture, migration to HttpOnly secure cookie-based refresh flow is recommended in a future iteration.

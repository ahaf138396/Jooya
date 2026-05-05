# CORS Frontend Diagnostics Report - 2026-05-05 07:37:21 UTC

## Issue Summary
Browser error:
- `Cross-Origin Request Blocked: ... http://radar:8000/api/radar/v1/sources?page_size=1000`
- `Reason: CORS request did not succeed`
- `Status code: (null)`

This indicates a **network reachability / origin mismatch** issue from browser to backend host, not merely API response status.

## Deep Root-Cause Analysis

### 1) Frontend API base URL behavior
In production mode, frontend resolves API base from `VITE_BASE_URL` if set. If not set, it uses same-origin.

### 2) Deployment wiring
`docker-compose` passes `RADAR_API_URL` into UI build as `VITE_BASE_URL`.
If this variable is set to `http://radar:8000`, the frontend bundle will call that absolute host directly from user browser.

### 3) Why it fails in browser
`radar` is an internal Docker DNS hostname and is generally **not resolvable from end-user browser network**. So browser request fails before receiving HTTP status, producing `(null)` and CORS-like failure text.

### 4) Why this bypasses existing proxy
Nginx in UI container has a correct `/api/` reverse proxy to `http://radar:8000`, but that only works when frontend uses relative path `/api/...` (same-origin). Absolute `http://radar:8000` bypasses UI proxy entirely.

## Fix Implemented
Patched frontend API client to detect container-only hosts (like `radar`) in `VITE_BASE_URL` and force same-origin mode (`""`) in production for those hosts.

Result:
- API requests become `/api/radar/v1/...`
- Browser talks to panel origin
- Nginx `/api/` proxy forwards to radar internally
- No direct browser resolution of `radar`

## Risk / Compatibility Review
- Public domains (e.g., `https://api.example.com`) remain unchanged.
- `localhost` and loopback remain unchanged for local workflows.
- Invalid URL strings keep previous fallback behavior.

## Additional Operational Recommendation
For production deployments, prefer keeping `VITE_BASE_URL` empty unless a public reachable API domain is intentionally used.


#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

rm -rf dist

echo "[smoke] building with empty VITE_BASE_URL (relative mode)"
VITE_BASE_URL="" npm run build >/tmp/radar-ui-build-empty.log

if ! rg -n --fixed-strings '"/api/' dist >/dev/null; then
  echo "[smoke][fail] expected relative /api calls in dist when VITE_BASE_URL is empty"
  exit 1
fi

if rg -n --fixed-strings 'http://radar:8000' dist >/dev/null; then
  echo "[smoke][fail] found unexpected baked host in dist for relative mode"
  exit 1
fi

echo "[smoke] building with explicit VITE_BASE_URL"
rm -rf dist
VITE_BASE_URL="https://example.invalid" npm run build >/tmp/radar-ui-build-absolute.log

if ! rg -n --fixed-strings 'https://example.invalid' dist >/dev/null; then
  echo "[smoke][fail] expected absolute API base host in dist when VITE_BASE_URL is set"
  exit 1
fi

if ! rg -n --fixed-strings '"/api/' dist >/dev/null; then
  echo "[smoke][fail] expected API path usage in dist output"
  exit 1
fi

echo "[smoke][ok] dist contains expected API base URL patterns"

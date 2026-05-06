#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="${ROOT_DIR}/schema_dumps"
TIMESTAMP="$(date -u +"%Y%m%d-%H%M%S")"
OUTPUT_FILE="${OUTPUT_DIR}/radar-schema-${TIMESTAMP}.sql"
LATEST_FILE="${OUTPUT_DIR}/radar-schema-latest.sql"

: "${RADAR_DATABASE_URL:=${DATABASE_URL:-}}"
if [[ -z "${RADAR_DATABASE_URL}" ]]; then
  echo "Error: RADAR_DATABASE_URL (or DATABASE_URL) must be set." >&2
  exit 1
fi

mkdir -p "${OUTPUT_DIR}"

TABLES=(
  public.sources
  public.urls_frontier
  public.robots_cache
  public.source_stats
  public.api_error_events
)

PG_DUMP_ARGS=(--schema-only --no-owner --no-privileges --dbname="${RADAR_DATABASE_URL}")
for table in "${TABLES[@]}"; do
  PG_DUMP_ARGS+=(--table="${table}")
done

pg_dump "${PG_DUMP_ARGS[@]}" > "${OUTPUT_FILE}"
cp "${OUTPUT_FILE}" "${LATEST_FILE}"

echo "Radar schema dump created: ${OUTPUT_FILE}"
echo "Latest copy updated: ${LATEST_FILE}"

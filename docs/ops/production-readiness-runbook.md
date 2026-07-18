# Jooya production readiness runbook

## Mandatory startup gates

- `ENV=production` requires a high-entropy `JWT_SECRET_KEY` with at least 32 characters. Placeholder values such as `change-me`, `admin`, `secret`, and `password` intentionally stop Radar at settings validation time.
- `ENV=production` requires `RATE_LIMIT_BACKEND=redis` plus `REDIS_URL`, so API throttling is enforced across all Radar replicas instead of per-process memory.
- Grafana credentials must be injected with `GRAFANA_ADMIN_USER` and `GRAFANA_ADMIN_PASSWORD`; the compose file no longer carries `admin/admin`.
- Crawler workers must run with `CRAWLER_AUTO_INIT_SCHEMA=false` in production. Apply Radar Alembic migrations before starting workers so Alembic is the single PostgreSQL schema authority.

## HA and DR baseline

- PostgreSQL: run managed PostgreSQL or a replicated cluster, enable PITR/WAL archiving, and test `pg_dump`/PITR restore at least monthly.
- MongoDB: run a replica set, enable scheduled logical backups, and test restore into an isolated environment.
- OpenSearch: use at least three manager/data-capable nodes for production and configure snapshot repositories with recurring snapshots.
- Redis: use a managed HA Redis or Sentinel/cluster mode for production rate limiting.

## Radar API errors

1. Check `JooyaApiHighErrorRate` in Prometheus/Alertmanager.
2. Inspect Radar logs by `trace_id` and path.
3. Confirm PostgreSQL health and Alembic head revision.
4. Roll back the last deployment if error rate remains above budget for 10 minutes.

## Crawler failures

1. Check queue lag and crawler failure counters.
2. Validate PostgreSQL, MongoDB, DNS, and target-site fetch errors separately.
3. If schema errors appear, stop crawlers and verify Alembic migration state before any worker restart.

## OpenSearch indexer failures

1. Inspect `jooya_opensearch_index_failure_total` and dead-letter records.
2. Verify OpenSearch cluster health, disk watermarks, and index mappings.
3. Replay dead-letter batches after the cluster is green and mappings are fixed.

## SLO targets

- Radar availability: 99.9% monthly successful non-5xx responses.
- Search freshness: 95% of accepted crawler documents indexed within 5 minutes.
- Crawler durability: no acknowledged frontier item is lost; failed items must be retryable or present in dead-letter storage.

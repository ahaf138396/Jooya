# Jooya Radar Service – Detailed Technical Report

## Overview
Jooya Radar is a FastAPI-based microservice that manages discovery and scheduling of crawl targets for the Jooya search engine. The service exposes REST APIs for source management, discovery, scheduling controls, and operational health, while background workers refresh sitemaps, robots.txt metadata, and aggregated statistics.

## Application Entry Point
- **FastAPI setup**: `radar.main` instantiates the FastAPI app, mounts versioned routers, and exposes the root endpoint (`/`) for basic service metadata. A middleware logs each request with latency and status. Interactive docs (`/docs`, `/redoc`) and the raw OpenAPI schema are disabled for deployment hardening. 【F:radar/main.py†L12-L42】
- **Routers**: The API prefix `/api/radar/v1` aggregates health, sources, discovery, scheduler, stats, and debug routes. 【F:radar/main.py†L14-L19】

## Configuration & Logging
- **Settings**: `radar.config.Settings` loads environment-driven configuration (database URL, host/port, log level, scheduler/robots/stats intervals, crawl limits, and user agent). Defaults and environment aliases are defined via Pydantic BaseSettings. 【F:radar/config.py†L7-L27】
- **Logging**: `radar.logging_config.configure_logging` sets global logging with ISO-like timestamps and a radar-specific logger; it honors `LOG_LEVEL` via settings. 【F:radar/logging_config.py†L1-L22】

## API Layer
### Dependencies
Shared dependencies wire repositories to services for request handlers. Database sessions come from `get_db_session`, and services are constructed per-request. 【F:radar/api/deps.py†L5-L35】

### Schemas
Pydantic models cover pagination, source CRUD, frontier entries, scheduler outputs, validation responses, and statistics. They map ORM entities to API responses with `from_attributes` config. 【F:radar/api/schemas.py†L11-L81】

### Routes
- **Health**: `/healthz` and `/readyz` endpoints validate service readiness and database connectivity. 【F:radar/api/routes/health.py†L9-L22】
- **Sources**: CRUD, activation toggles, pagination, seed rescheduling, and per-source statistics endpoints reside under `/sources`. Input validation surfaces as HTTP 400/404 responses. 【F:radar/api/routes/sources.py†L13-L69】
- **Discovery**: Refresh sitemap for a source (parses URLs and schedules into frontier), refresh seeds, and validate arbitrary URLs against robots.txt while matching known sources by host. 【F:radar/api/routes/discovery.py†L13-L54】
- **Scheduler**: Run a single scheduler iteration and force recrawl for a source with timestamp injection. 【F:radar/api/routes/scheduler.py†L12-L21】
- **Stats**: Aggregate stats for all sources via `/stats/sources`. 【F:radar/api/routes/stats.py†L12-L15】
- **Debug**: Sample frontier entries filtered by source/status for inspection. 【F:radar/api/routes/debug.py†L12-L19】

## Documentation & Release Notes
- **Changelog**: Historical commit log and unreleased notes live in `CHANGELOG.md` for quick auditability. 【F:CHANGELOG.md†L1-L27】

## Domain Model
- **Enums**: `SourceKind` (WEBSITE, RSS, API) and `FrontierStatus` (PENDING, SCHEDULED, IN_PROGRESS, DONE, FAILED, SKIPPED_ROBOTS). 【F:radar/domain/models.py†L13-L27】
- **Source**: Core crawl source metadata with relationships to stats and frontier entries; includes priority, optional metadata, and JSONB crawl policy. 【F:radar/domain/models.py†L29-L48】
- **UrlFrontier**: Unique URLs per source with scheduling metadata, status tracking, retry information, and timestamps. Unique constraint on `(url, source_id)` plus index by source/status. 【F:radar/domain/models.py†L51-L79】
- **RobotsCache**: Stores fetched robots.txt content, expiry, crawl delay, and validation flags per host. 【F:radar/domain/models.py†L82-L91】
- **SourceStats**: Aggregated per-source counts (discovered, scheduled, failed), success rate, last success/failure timestamps, and update time. 【F:radar/domain/models.py†L94-L110】

## Services
- **SourcesService**: Validates and creates sources (merging default crawl policy and category-based recrawl hints), updates/activates/deactivates records, paginates listings, and ensures seed URLs include scheme/host. 【F:radar/domain/services/sources_service.py†L18-L82】
- **DiscoveryService**: Generates seed URLs (adds common section paths for websites), fetches & parses sitemaps via `httpx`, normalizes/filter URLs to source host, and deduplicates results. 【F:radar/domain/services/discovery_service.py†L16-L57】
- **SchedulerService**: Schedules seeds and recrawls respecting configured limits, updates frontier entries, and exposes force-recrawl plus whole-iteration execution for all active sources. 【F:radar/domain/services/scheduler_service.py†L16-L63】
- **RobotsService**: Downloads robots.txt, caches results with expiry/crawl delay, defers to parser for allow rules, and optimistically allows while refreshing stale/absent entries. 【F:radar/domain/services/robots_service.py†L16-L57】
- **StatsService**: Aggregates frontier counts into SourceStats (including success rates and last success/failure times) per source or across all sources. 【F:radar/domain/services/stats_service.py†L13-L40】

## Infrastructure
- **Database**: SQLAlchemy engine/session factory built from `DATABASE_URL`. `Base` provides declarative model base and `get_db_session` yields scoped sessions for API usage. 【F:radar/infra/db.py†L1-L19】
- **Repositories**: CRUD/data access layer encapsulating SQL for sources, frontier, robots cache, and stats.
  - Sources: seed/kind lookup, filtered listing with pagination, update semantics. 【F:radar/infra/repositories/sources_repo.py†L1-L49】
  - Frontier: upsert with conflict handling, recrawl candidate selection, scheduling updates, sampling, and status-based counts/time lookups. 【F:radar/infra/repositories/frontier_repo.py†L1-L69】
  - Robots: host-based retrieval, upsert, and refresh needs detection using expiry. 【F:radar/infra/repositories/robots_repo.py†L1-L21】
  - Stats: upsert, fetch by source, and list helpers. 【F:radar/infra/repositories/stats_repo.py†L1-L20】

## Utilities
- **URL helpers**: Normalize URLs (drop fragments, optional base joining) and extract hosts. 【F:radar/utils/urls.py†L1-L11】
- **Robots parser wrapper**: Thin adapter over `urllib.robotparser` to query allow rules and crawl delays with safe integer coercion. 【F:radar/utils/robots_parser.py†L1-L17】

## Background Workers
Daemon-style scripts continuously perform maintenance:
- **Scheduler worker**: Runs scheduler iterations on a configurable interval to enqueue seeds and recrawls. 【F:radar/workers/scheduler_worker.py†L1-L24】
- **Robots worker**: Refreshes robots.txt caches for hosts needing updates, sleeping between cycles per configuration. 【F:radar/workers/robots_worker.py†L1-L20】
- **Stats worker**: Periodically recomputes SourceStats for all sources. 【F:radar/workers/stats_worker.py†L1-L18】

## Running & Operations
- **Local development**: Launch FastAPI with `uvicorn radar.main:app --reload --host 0.0.0.0 --port 8000`. 【F:README.md†L7-L10】
- **Manual workers**: Entry commands for scheduler, robots, and stats workers are provided for independent execution. 【F:README.md†L12-L16】

## Behavior Summary
1. Sources define seeds/sitemaps; discovery generates/normalizes URLs.
2. Scheduler writes URLs into the frontier (status SCHEDULED) respecting per-run limits and recrawl policies.
3. Robots metadata is cached and consulted before validation calls, with optimistic allowance during refresh.
4. Stats aggregate counts and timestamps from frontier into per-source metrics.
5. API endpoints surface management, diagnostics, and manual refresh triggers for each subsystem.

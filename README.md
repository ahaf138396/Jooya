# Jooya

**Jooya is a modular web-crawling and web-intelligence project.** Its current codebase combines a source and crawl-control API, an asynchronous crawler, content extraction and quality signals, an operator dashboard, and an isolated website-analysis workflow. OpenSearch indexing and search configuration are present as separate building blocks, but the repository does not currently wire them into one end-to-end search product.

> **Project status:** This README describes capabilities found in the repository source and configuration. It distinguishes implemented code from the current Docker Compose stack and from production-readiness targets. It does not imply that the whole system is deployed, highly available, or production-verified.

## What is in the repository

| Component | Responsibility | Current implementation |
|---|---|---|
| **Jooya Radar** | Source management, crawl scheduling, URL discovery, frontier ownership, authentication, statistics, and operator APIs | FastAPI service backed by PostgreSQL |
| **JooyaCrawler** | Fetch scheduled URLs, parse pages and feeds, extract content, evaluate page quality, and report crawl outcomes | Asynchronous Python workers; consumes Radar's PostgreSQL frontier |
| **Radar UI** | Operator interface for managing and observing the crawler system | React, TypeScript, Vite, Tailwind CSS, and Recharts |
| **Website Analysis** | Run a bounded website audit and produce explainable findings and scores | Separate Radar Analysis Run workflow; up to 10 same-site pages per run |
| **OpenSearch Indexer** | Bulk upsert document payloads into OpenSearch with retry and dead-letter handling | Standalone Python entry point with a JSONL/stdin queue adapter |
| **Observability configuration** | Metrics and log collection components | Prometheus, Grafana, Loki, and Promtail configurations |

## Architecture

The main crawl-control path is based on a shared PostgreSQL frontier. Radar owns source definitions and scheduling intent; the crawler claims scheduled tasks, executes them, and records execution outcomes and extracted data.

```mermaid
flowchart LR
    Operator[Operator] --> UI[Radar UI]
    UI --> API[Jooya Radar API]
    API --> PG[(PostgreSQL)]
    API --> Scheduler[Scheduler and Discovery]
    Scheduler --> PG
    PG --> Crawler[JooyaCrawler workers]
    Crawler --> PG
    Crawler --> Mongo[(MongoDB content and metadata)]
    Crawler --> Metrics[Prometheus metrics endpoint]

    API --> Analysis[Bounded Analysis Run]
    Analysis --> PG

    Indexer[Standalone OpenSearch Indexer] --> OS[(OpenSearch)]
    JSONL[JSONL or stdin input] --> Indexer
    OS --> Dashboards[OpenSearch Dashboards]

    Metrics --> Prom[Prometheus]
    Logs[Container and system logs] --> Promtail[Promtail] --> Loki[Loki)
    Prom --> Grafana[Grafana]
    Loki --> Grafana
```

The OpenSearch path is intentionally shown separately: the indexer currently accepts JSONL input (file or stdin) and the Compose file does not run it as a service or connect it to the crawler's output path. The repository therefore contains indexing infrastructure and search-engine guidance, not a verified live crawler-to-search pipeline or a separate search API.

## Jooya Radar

Radar is the control plane for the main crawler workflow.

Implemented areas include:

- Create, update, enable, disable, list, and inspect crawl sources.
- Schedule source seeds, request recrawls, and manage scheduler execution.
- Discover URLs from sitemaps, RSS/Atom feeds, and HTML links.
- Validate and normalize discovered URLs before adding them to the frontier.
- Maintain crawl planning and task lifecycle state in PostgreSQL.
- Refresh and evaluate robots.txt policies, including crawl-delay information and configurable failure behavior.
- Provide source statistics, frontier views, URL inspection, health/readiness endpoints, and operator APIs.
- Authenticate operators using access and refresh tokens, refresh-token rotation and revocation, password changes, and authentication audit events.

**Queue ownership:** Radar is the source of truth for the `urls_frontier` queue and its scheduling fields. The crawler consumes scheduled work and reports execution outcomes. See [Data Contract](data_contract.md).

## JooyaCrawler

JooyaCrawler is an asynchronous Python worker system that reads scheduled tasks from Radar's PostgreSQL frontier. It is not a second independent source of scheduling truth.

Capabilities visible in the crawler implementation include:

- Concurrent workers with startup supervision, graceful shutdown, and adaptive worker-pool sizing.
- Schema-readiness checks and strict/degraded startup modes.
- HTTP fetching with response-size limits, request timing, and content-type detection.
- HTML, XML sitemap, RSS, and Atom/feed discovery and processing.
- Content extraction that filters common navigation, advertising, and page-noise elements.
- Structural and content features such as word counts, text-to-HTML ratio, link density, headings, list structure, and metadata.
- Persian/Arabic-script signals and language-confidence features.
- Rule-based page classification and quality/spam decisions.
- Exact-text hashing and SimHash-based near-duplicate signals.
- Per-domain crawl policies, request pacing, robots.txt checks, crawl-delay handling, and adaptive backoff.
- PostgreSQL frontier and crawl-state integration, plus MongoDB-backed content/metadata storage.
- Prometheus metrics for worker activity, fetches, extraction, duplicates, language signals, robots decisions, queue state, and adaptive concurrency.

Some extraction paths support optional ML-assisted ranking with heuristic/rule-based fallback. That should not be read as a claim that an ML model is always enabled or required for normal crawler operation.

## Website Analysis

Radar also exposes an isolated **Analysis Run** workflow through the dashboard.

- Accepts a public HTTP(S) website URL and restricts analysis to the submitted site's host/port scope.
- Checks DNS destinations to reject private, local, reserved, and non-public addresses; the implementation notes that DNS rebinding cannot be completely eliminated without network-level resolver pinning.
- Follows checked same-site redirects and limits each response to 2 MiB.
- Discovers and analyzes up to 10 pages per run.
- Captures page title, meta description, language metadata, canonical and robots metadata, H1 count, visible word count, headings, links, and Persian/Arabic-script character counts.
- Produces deterministic findings, evidence, recommendations, category scores, an overall score, and page/rule coverage.
- Preserves partial results when individual pages fail.
- Offers a prepared offline demo snapshot and a browser print view that can be saved as PDF.

The scoring rules are explainable heuristics for this workflow. They are **not** search-engine rankings or a complete measure of website quality. The Analysis Run crawler is a bounded workflow and should not be confused with the continuously scheduled JooyaCrawler pipeline.

## Content indexing and search

The repository includes:

- An OpenSearch 2.x deployment definition and OpenSearch Dashboards.
- A standalone indexer that builds bulk upsert requests, derives deterministic document IDs, retries transient failures with backoff, and records exhausted or non-retryable messages in a dead-letter path.
- Prometheus counters, a queue-lag gauge, and batch-latency metrics in the indexer.
- A Persian-focused OpenSearch guide covering analyzers/fields, BM25, boolean, phrase, prefix, wildcard, range, fuzzy, and related query patterns.

The current indexer adapter supports **JSONL from a file or stdin**. Its queue contract is injectable, but the configured runtime adapter does not currently provide a Redis Streams, Kafka, or other broker consumer. The indexer is not included in `core/docker-compose.yml`; no crawler-to-indexer handoff or end-user search API is established by the current Compose configuration. Treat these pieces as an integration boundary, not as a completed search service.

## Technology

| Area | Technologies |
|---|---|
| Backend APIs | Python, FastAPI, SQLAlchemy, Pydantic |
| Crawler | Python, asyncio, HTTPX, asyncpg, Tortoise ORM |
| Operator UI | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| Relational storage | PostgreSQL |
| Document/metadata storage | MongoDB |
| Queue and rate-control support | PostgreSQL frontier; Redis for shared rate limiting |
| Search infrastructure | OpenSearch, OpenSearch Dashboards |
| Metrics and logs | Prometheus, Grafana, Loki, Promtail |
| Packaging and local orchestration | Docker, Docker Compose |
| Edge/runtime documentation | Linux and Nginx deployment guidance |

## Local infrastructure

The Compose definition in `core/docker-compose.yml` includes PostgreSQL, MongoDB, Redis, Radar API, Radar UI, JooyaCrawler, Prometheus, Loki, Promtail, Grafana, OpenSearch, and OpenSearch Dashboards.

It is best treated as a **development/reference stack**, not as a production HA deployment:

- Published service ports are bound to localhost.
- OpenSearch is configured as a single node with its security plugin disabled.
- Redis is a single instance.
- The Compose file does not include the standalone OpenSearch Indexer or an Alertmanager service.
- The current Prometheus scrape configuration targets the crawler's `/metrics` endpoint. Alert rules also refer to Radar API and indexer metrics, but those components are not configured as scrape targets in that file.
- The Compose file's environment defaults are not a substitute for the stricter production startup requirements.

See [the production-readiness runbook](docs/ops/production-readiness-runbook.md) before treating the stack as deployable infrastructure. It documents required production settings and recommends HA/backup arrangements for PostgreSQL, MongoDB, OpenSearch, and Redis.

## Observability

Crawler instrumentation includes worker and request counters, latency histograms, queue and backpressure gauges, extraction metrics, duplicate signals, language-confidence signals, robots outcomes, and adaptive concurrency metrics.

The repository also contains Prometheus alert rules and a Loki/Promtail log pipeline. Configuration presence is not proof that every alert is currently firing or every metric is collected: the active Prometheus scrape configuration currently lists only the crawler target. The indexer exposes its own metrics endpoint when run separately, but it is not part of the Compose stack.

## Operational notes and limitations

- Apply and verify database migrations before production crawler startup; the runbook requires crawler schema auto-initialization to be disabled in production.
- Production Radar configuration requires a high-entropy JWT secret and Redis-backed API rate limiting.
- The checked-in Compose OpenSearch configuration is single-node and has security disabled; it is not suitable as-is for an exposed production cluster.
- Production availability, search-freshness, and crawler-durability values in the runbook are **targets**, not measured service-level results.
- A scoring implementation report records focused tests passing, but also documents three failures in the then-current full test suite and notes that PostgreSQL migration/runtime verification was still pending at the time of that report. Re-run the current test suite and deployment checks before relying on those historical results.

## Repository guides

- [Radar ↔ Crawler data contract](data_contract.md)
- [OpenSearch and Persian search guide](docs/search_guide.md)
- [Production-readiness runbook](docs/ops/production-readiness-runbook.md)
- [Analysis findings and scoring implementation report](reports/ExhibitionMVPScoringReport.md)

---

Jooya is being developed as a modular foundation for collecting, understanding, and organizing web data. Its architecture separates crawl policy, crawl execution, content analysis, operator workflows, and search infrastructure so that these capabilities can evolve without overstating what is already connected.

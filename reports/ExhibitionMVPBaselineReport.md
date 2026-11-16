# Exhibition MVP Baseline Report

- Workstream: EX-01 — Baseline & Architecture
- Audit date: 2026-11-16
- Repository: `ahaf138396/Jooya`
- Branch audited: `master`
- HEAD: `586b8f78532edbc3ff7d1556059f1eb9bedf8408` (2026-10-19T18:14:29Z)
- Related issue: #99
- Status: Static audit completed; live runtime verification pending

## 1. Executive summary

Jooya contains reusable crawling, extraction, content-quality, Radar scheduling, authentication, and operational-dashboard components. It does not currently contain an independent website-assessment workflow.

The main MVP gap is an isolated Analysis Run with its own lifecycle, page budget, evidence, findings, and result. The existing Crawler and Radar queue are built around long-lived Sources and shared crawl operations. They should be treated as reusable infrastructure, not as an already-complete assessment product.

Static inspection also found deployment reproducibility, schema-contract, page-budget, and URL-safety concerns. No live runtime claims are made in this report.

## 2. Repository baseline

| Item | Observed state |
|---|---|
| Default branch | `master` |
| HEAD | `586b8f78532edbc3ff7d1556059f1eb9bedf8408` |
| Branches | Only `master` returned |
| GitHub Actions | No workflow files under `.github/` |
| Branch protection | Disabled; no required status checks |
| Analysis module | No dedicated `jooya_analysis` found |
| Analysis Run model/API | Not found |
| Existing UI | Radar operational panel, not assessment-results UI |
| Live runtime access | Not available in this audit session |

The latest commit on `master` is dated 2026-10-19, approximately four weeks before this audit.

## 3. Deployment and runtime wiring

### 3.1 Compose findings

The Compose file defines PostgreSQL, MongoDB, Redis, Radar API, Radar UI, Crawler, Prometheus, Loki, Promtail, Grafana, OpenSearch, and OpenSearch Dashboards.

Static findings:

1. Compose references `core/configs/mongo/init-mongo.js`, `core/configs/redis/redis.conf`, and `core/configs/redis/users.acl`. These files are absent from the tracked tree. The root ignore rules and `core/configs/.gitignore` exclude configuration content.
2. No tracked `.env.example` or equivalent environment template was found, although Compose requires deployment values.
3. Crawler declares a dependency on Redis only. Its startup path initializes PostgreSQL and MongoDB as well. PostgreSQL and MongoDB healthchecks exist, but Crawler does not wait for either to become healthy.
4. Compose passes `DEPTH`; Crawler reads `MAX_DEPTH`. The intended depth limit is not wired under the name consumed by the application.
5. Compose does not pass `MAX_PAGES`. Crawler YAML sets `max_pages: null`, so the page cap is disabled by default.
6. Compose sets Radar `APP_HOST` and `APP_PORT`, but the Radar Dockerfile hard-codes Uvicorn host and port 8000. Compose publishing and healthcheck are also hard-coded to 8000. Changing `RADAR_PORT` will not change the actual listener.
7. Crawler has no Compose healthcheck.

### 3.2 Database bootstrap and migration path

The five tracked Radar Alembic migrations form a chain ending at `20260530_120000`. The root migration assumes `urls_frontier` already exists and alters indexes; it does not create the foundational `sources` and `urls_frontier` tables.

Radar's Dockerfile starts Uvicorn directly. Compose defines no migration service and does not run `alembic upgrade head`.

Crawler's `init_postgres()` registers only its Tortoise page/content/error/domain-policy models. It does not register Radar's SQLAlchemy `Source` or `UrlFrontier` models. Its compatibility SQL handles PageMetadata, not the foundational Radar tables.

A separate `services/JooyaCrawler/scripts/export_schema.py` contains base schema DDL, but Compose does not invoke it. Therefore a clean database cannot be assumed to become fully usable through `docker compose up` alone. The deployment bootstrap sequence and live database state remain unverified.

### 3.3 Schema snapshot/test-fixture mismatch

Both `services/JooyaCrawler/tests/test_schema_sync.py` and `services/jooya_radar/test/test_migration_compatibility.py` read:

`core/configs/structure_only.sql`

That file is absent from the current repository tree. The Crawler export script defaults to `crawler/structure_only1.sql`; the Radar dump script writes under `services/jooya_radar/schema_dumps/`. Neither generates the path expected by these tests. The `core/configs/.gitignore` wildcard also excludes files in that directory.

This is a clean-checkout test-fixture reproducibility blocker until the expected path and generation process are reconciled.

## 4. Radar ↔ Crawler data-contract audit

The existing `data_contract.md` declares Radar as canonical queue owner: Radar plans/schedules tasks; Crawler consumes tasks and reports execution outcomes.

### 4.1 Queue ownership mismatch

`SourceFrontierBootstrapper.enqueue_active_source_seeds()` queries active Sources and calls `RadarQueueManager.enqueue_url()` directly. The Crawler process therefore performs seed planning and writes frontier entries. This conflicts with the documented Radar ownership boundary unless this path is explicitly redefined as a Radar-owned bootstrap workflow.

### 4.2 Frontier identity/schema mismatch

| Component | Conflict key / relationship |
|---|---|
| Radar ORM `UrlFrontier` | Unique `(url, source_id, task_kind)` |
| Radar `FrontierRepository` | `ON CONFLICT (url, source_id, task_kind)` |
| Crawler `RadarQueueManager` | `ON CONFLICT (url, task_kind)`, then insert into `frontier_url_sources` |

The tracked Crawler schema bootstrap creates the three-column unique constraint and does not create `frontier_url_sources`, although Crawler queue SQL inserts into that table. The schema-sync test accepts either unique-key shape and does not assert the association table exists.

This is a concrete integration mismatch. Choose one canonical model and align Radar ORM, repository, Crawler SQL, schema bootstrap, tests, and `data_contract.md` together. Do not patch only one query.

### 4.3 Correlation ID — corrected finding

Correlation is partially implemented:
- Radar `UrlFrontier` has `correlation_id`, added by migration.
- Crawler dequeue returns it.
- `FrontierTask` carries it.
- Worker logs it for `task_dequeued`.

So it would be incorrect to say correlation is not propagated at all. However, `RadarQueueManager.enqueue_url()` does not accept a `correlation_id` argument, and the Crawler bootstrap/enqueue path does not set it. Coverage is incomplete for tasks created through that path.

## 5. Page-budget audit

The current `MAX_PAGES` implementation is not a strict per-analysis 10-page limit:

- It is optional and disabled by default.
- Startup counts all `urls_frontier` rows with status `DONE`.
- The count is not scoped by Source, Analysis Run, or task kind.
- `mark_done()` increments the same process-local counter.
- `dequeue_task()` checks the counter before selecting/locking a task; concurrent workers can pass the check together.
- Completed sitemap/feed tasks are not separated from eligible HTML pages.

Consequences: the limit is global to the shared frontier, can include unrelated work, is not HTML-specific, and can be exceeded under concurrency.

**MVP requirement:** enforce page admission atomically per Analysis Run and count only the page types included in the product's 10-page promise.

## 6. Persistence suitability

| Existing entity | Current role | Missing for MVP |
|---|---|---|
| `CrawledPage` | URL, HTTP status, title, preview, fetched time | Analysis Run association |
| `PageMetadata` | Canonical URL, duplicate identity, source/routing metadata | Run association / evidence snapshot |
| `PageMetadataAnalytics` | Quality, language, spam, extraction metrics | Run-specific evidence snapshot |
| `PageDecision` | Versioned decision for a page | Run-level Finding and rationale |
| `OutboundLink` | Links discovered from a page | Explicit Run ownership |
| `CrawlErrorLog` | URL and fetch error | Run correlation/lifecycle |
| Radar `Source` / `UrlFrontier` | Long-lived Source and shared queue | Short-lived Analysis Run lifecycle |

No `AnalysisRun`, `AnalysisFinding`, or equivalent assessment-result model/API was found. The global URL uniqueness on `CrawledPage` also means later crawls can update an existing URL record. A previously issued report needs a deliberate per-Run evidence snapshot.

## 7. Security and authentication

### 7.1 URL validation / SSRF

Radar `normalize_url()` normalizes and removes fragments; it does not itself enforce HTTP(S), resolve DNS, reject private/reserved IPs, or validate the final network destination. `/discovery/validate-url` checks normalized URL and Robots policy, not SSRF safety.

`DiscoveryService._fetch()` uses `follow_redirects=True`; the inspected path does not validate each redirect destination. Crawler's link filter checks scheme, host presence, blocked extensions, and registered-domain equality, but does not reject private/reserved destinations.

For user-supplied URLs, SSRF controls must cover initial URLs, DNS resolution, redirects, and actual outbound connections. Robots compliance is not an SSRF defense.

### 7.2 Admin bootstrap password-change flow

The user migration seeds an admin account with a weak initial password and `must_change_password=true`. Login rejects this state with HTTP 403 before issuing tokens. The `/auth/change-password` route requires authentication. No unauthenticated first-login password-change mechanism was found in the inspected route set.

This creates a bootstrap deadlock unless an out-of-band administrative procedure changes the account state. The seed credential must not be treated as a production credential.

### 7.3 Rate limiting

Radar production settings require `RATE_LIMIT_BACKEND=redis` and a Redis URL, but the middleware in `radar/main.py` stores request buckets in a process-local Python dictionary and has a TODO to replace it with a shared backend. The setting does not currently switch the middleware to Redis; multiple Radar processes would not share rate-limit state.

## 8. Reusable capabilities

Reuse candidates:
- asynchronous HTTP crawling and worker supervision;
- PostgreSQL frontier dequeue using `FOR UPDATE SKIP LOCKED`;
- Robots handling and domain rate-limiting support;
- sitemap/RSS discovery;
- HTML extraction and metadata persistence;
- duplicate detection and content-quality signals;
- page-level decision engine;
- API error contract and trace logging;
- existing Radar API and authentication structure.

The decision engine supplies page-level evidence; it is not a website-level evaluation engine. The MVP needs separate criteria, evidence aggregation, coverage/unknown states, findings, and scoring.

## 9. EX-01 recommendations

1. Do not attach exhibition analyses directly to the existing global Source crawl budget.
2. Introduce an explicit Analysis Run boundary before connecting Crawler to the product workflow.
3. Keep Crawler as a worker/evidence producer behind a Run-aware coordinator.
4. Resolve frontier identity and source-association schema before reusing the queue.
5. Enforce the 10-page limit atomically per Run.
6. Implement SSRF-safe URL validation at the outbound-request boundary, including redirects and DNS/IP checks.
7. Preserve per-Run evidence snapshots.
8. Separate Findings and website scores from the existing page content-quality score.
9. Keep Radar's operational dashboard separate from the exhibition assessment UI.
10. Do not begin product implementation until runtime baseline and data contract are confirmed.

## 10. Runtime verification pending

This audit used repository files and GitHub metadata. No shell, Docker daemon, deployment host, database connection, or live service endpoint was available.

Not executed:
- Compose interpolation and bind-mount validation;
- actual container startup/health;
- PostgreSQL/MongoDB/Redis connectivity from Crawler;
- deployed Alembic revision;
- live presence/definition of `urls_frontier` and `frontier_url_sources`;
- actual frontier unique indexes;
- live service logs;
- controlled end-to-end crawl.

Run from the deployment checkout:

```bash
cd core
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=200 postgres mongo redis radar crawler
```

Database schema:

```bash
docker compose exec postgres sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\\dt+"'
docker compose exec postgres sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\\d+ urls_frontier"'
docker compose exec postgres sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\\d+ frontier_url_sources"'
```

Migration state:

```bash
docker compose exec radar sh -lc 'alembic current && alembic heads'
```

Redact credentials, tokens, connection strings, and personal data before sharing output.

## 11. Verification record

| Check | Result |
|---|---|
| GitHub branch/HEAD inspection | Completed |
| Repository tree and deployment-file inspection | Completed |
| Compose/static environment mapping review | Completed |
| Radar/Crawler queue and persistence contract review | Completed |
| Migration-chain/schema-bootstrap review | Completed |
| Static security/auth review | Completed |
| Docker Compose validation | Not run — no deployment shell |
| Live service/database checks | Not run — no deployment connection |
| Software tests | Not run — report-only change; no tests required |

## 12. Evidence files inspected

- `core/docker-compose.yml`
- `data_contract.md`
- `core/checks/check_radar_env_alignment.py`
- `services/JooyaCrawler/crawler/main.py`
- `services/JooyaCrawler/crawler/storage/radar_queue_manager.py`
- `services/JooyaCrawler/crawler/storage/source_frontier_bootstrap.py`
- `services/JooyaCrawler/crawler/storage/postgres/postgres_init.py`
- `services/JooyaCrawler/crawler/storage/models/page_model.py`
- `services/JooyaCrawler/crawler/storage/models/page_metadata_model.py`
- `services/JooyaCrawler/crawler/worker.py`
- `services/JooyaCrawler/scripts/export_schema.py`
- `services/JooyaCrawler/tests/test_schema_sync.py`
- `services/jooya_radar/Dockerfile`
- `services/jooya_radar/radar/config.py`
- `services/jooya_radar/radar/main.py`
- `services/jooya_radar/radar/domain/models.py`
- `services/jooya_radar/radar/api/routes/auth.py`
- `services/jooya_radar/radar/domain/services/discovery_service.py`
- `services/jooya_radar/radar/infra/repositories/frontier_repo.py`
- `services/jooya_radar/alembic/env.py`
- `services/jooya_radar/alembic/versions/`
- `services/jooya_radar/test/test_migration_compatibility.py`

---

**Conclusion:** EX-01 has established a static baseline and identified concrete blockers in runtime reproducibility, queue/schema agreement, page-budget isolation, and URL safety. Live runtime evidence remains necessary before the baseline can be marked fully verified.

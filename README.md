# Jooya

**Jooya is a modular web-crawling and Persian-oriented web-intelligence codebase.** It combines a crawl-control plane, asynchronous workers, layered HTML extraction and content filtering, explainable document-quality decisions, operational telemetry, and separate building blocks for indexing and Persian search.

This repository contains more than a crawler, but it is important to distinguish implemented runtime paths from optional model backends, standalone utilities, reference configurations, and future-facing search recipes. This README documents those boundaries rather than presenting disconnected components as one finished search product.

> **Status and scope.** The descriptions below are based on source code, configuration, tests, and repository reports. They do not claim that every optional feature is enabled, every integration is wired into the live crawl path, or that the system has passed a production deployment rehearsal.

## Contents

- [System at a glance](#system-at-a-glance)
- [Architecture and data ownership](#architecture-and-data-ownership)
- [Radar control plane](#jooya-radar)
- [Crawler execution pipeline](#jooyacrawler)
- [Extraction and content filtering](#extraction-and-content-filtering)
- [Quality and decision engine](#quality-and-decision-engine)
- [Duplicate detection](#duplicate-detection)
- [Queues, rate control, and backpressure](#queues-rate-control-and-backpressure)
- [Observability and monitoring](#observability-and-monitoring)
- [Indexing and Persian search components](#indexing-and-persian-search-components)
- [Website Analysis workflow](#website-analysis-workflow)
- [Configuration reference](#configuration-reference)
- [Storage model](#storage-model)
- [Local infrastructure and production boundaries](#local-infrastructure-and-production-boundaries)
- [Verification and known limitations](#verification-and-known-limitations)
- [Repository map](#repository-map)

## System at a glance

| Subsystem | Purpose | Implementation status |
|---|---|---|
| **Jooya Radar** | Source lifecycle, scheduling, discovery, PostgreSQL frontier, authentication, operator APIs | Implemented FastAPI control plane |
| **JooyaCrawler** | Fetching, parsing, extraction, quality evaluation, deduplication, persistence | Implemented asynchronous worker pipeline |
| **Radar UI** | Operator interface for sources, scheduler, frontier, health, statistics, and analysis runs | React + TypeScript dashboard |
| **Content decision engine** | Rule-based quality, spam, language, and indexability decisions | Implemented, versioned rules (decision:v3) |
| **Optional extraction ML** | Block and sentence ranking with model-backed inference and heuristic fallback | Integration points implemented; disabled by default; model artifacts are not included |
| **Redis domain rate limiter** | Shared per-domain pacing, concurrency, latency throttling, and circuit pause | Used by crawler workers when Redis is available; safely bypassed if unavailable |
| **Redis Streams task adapter** | Consumer groups, ACK, pending-message recovery, and DLQ | Implemented as a separate adapter; not the active Radar frontier path |
| **OpenSearch indexer** | Bulk upsert, deterministic IDs, retry/backoff, DLQ, metrics | Standalone service; default input is JSONL/stdin |
| **JooyaSearch synonym builder** | Persian synonym collection, normalization, merging, and export | Standalone offline utility |
| **OpenSearch Persian mapping and guide** | Persian analyzers, field mappings, and query recipes | Mapping and documentation exist; no end-user search API is established here |
| **Observability stack** | Crawler metrics and centralized logs | Prometheus/Grafana/Loki/Promtail configuration and dashboard definition are present |

## Architecture and data ownership

The main crawl path uses **Radar's PostgreSQL frontier** as its canonical scheduling queue. Radar owns planning; crawler workers own execution outcomes and extraction artifacts.

~~~mermaid
flowchart LR
    Operator[Operator] --> UI[Radar UI]
    UI --> Radar[Jooya Radar API]
    Radar --> PG[(PostgreSQL)]
    Radar --> Scheduler[Scheduler and Discovery]
    Scheduler --> PG
    PG --> Workers[JooyaCrawler workers]
    Workers --> PG
    Workers --> Mongo[(MongoDB content and metadata)]
    Workers --> Redis[(Redis domain rate control)]
    Workers --> Metrics[Crawler /metrics]

    Workers --> Quality[Extraction and decision pipeline]
    Quality --> PG
    Quality --> Mongo

    Metrics --> Prom[Prometheus]
    Logs[Container logs] --> Promtail[Promtail] --> Loki[Loki]
    Prom --> Grafana[Grafana]
    Loki --> Grafana

    JSONL[JSONL / stdin] --> Indexer[Standalone OpenSearch Indexer]
    Indexer --> OS[(OpenSearch)]
    OS --> Dashboards[OpenSearch Dashboards]

    Synonyms[Offline Persian synonym builder] --> SynonymFiles[TXT / JSON / CSV]
    SynonymFiles -. manual deployment / integration .-> OS
~~~

The OpenSearch and synonym paths are deliberately shown as separate components. The checked-in code does not establish a live, end-to-end crawler → broker → indexer → user-facing search API path. Likewise, the Redis Streams adapter is not the queue used by the current worker entry point: main.py creates RadarQueueManager, which consumes Radar's PostgreSQL frontier.

### Radar ↔ Crawler ownership contract

The [data contract](data_contract.md) defines the write boundaries:

- **Radar owns** source definitions, source activation, scheduling intent, frontier planning fields, priority, task kind, and recrawl policy.
- **Crawler owns** execution outcomes, HTTP/error results, extracted content, crawler metadata, and runtime crawl telemetry.
- Crawler workers do not independently become the authority for source ownership or scheduling policy.
- correlation_id is propagated for task-level tracing and must not be used as a Prometheus label because of cardinality.

This split is intended to prevent competing queue owners, inconsistent task state, and accidental overwrite of scheduling decisions.

## Jooya Radar

Radar is the control plane implemented with FastAPI and PostgreSQL.

### Source and scheduling operations

- Create, update, list, inspect, enable, and disable crawl sources.
- Seed sources and schedule recrawls.
- Trigger one-off scheduler runs and force recrawls.
- Apply per-run and per-source frontier limits.
- Discover URLs from sitemaps, RSS/Atom feeds, and HTML links.
- Validate and normalize discovered URLs before frontier insertion.
- Maintain scheduling timestamps, priorities, task kinds, and correlation IDs.
- Refresh and evaluate robots.txt state and policy.
- Expose source statistics, frontier views, URL inspection, health/readiness, and operator endpoints.

### Authentication and API controls

The repository includes access/refresh-token authentication, refresh-token rotation and revocation, password changes, authentication audit events, and API error-event handling. Production configuration has explicit startup gates for JWT secret strength and Redis-backed API rate limiting.

### Scheduler and frontier

The frontier is persisted in PostgreSQL. Radar schedules work; crawler workers claim scheduled tasks and report completion, failure, skip, or reschedule outcomes. See [data_contract.md](data_contract.md) for the ownership rules and correlation-ID contract.

## JooyaCrawler

JooyaCrawler is an asynchronous Python worker system. Its current entry point connects to PostgreSQL through RadarQueueManager, connects to MongoDB, starts a Prometheus endpoint, checks frontier schema readiness, bootstraps source-frontier state, and then starts supervised workers.

### Worker lifecycle and resilience

- Async HTTP fetching through HTTPX.
- Worker-pool supervisor with configurable minimum/maximum workers.
- Dynamic worker scaling based on queue lag and observed p95 request latency.
- Graceful shutdown and task cancellation handling.
- PostgreSQL schema preflight before workers are started.
- **Strict startup:** schema-readiness failure stops startup.
- **Degraded startup:** service can remain alive without workers while periodically retrying schema readiness.
- CPU-bound HTML parsing is moved off the event loop through a process pool.
- Optional GPU inference uses a bounded thread pool and semaphore; CPU fallback is supported by the model backend selection logic.
- Task-level failures are rescheduled with bounded retry handling; terminal failures are recorded.

### Fetch and document routing

Before content extraction, the worker applies several gates:

1. **robots.txt:** allow/deny/retry policy is evaluated before network fetch. Fetch/parse failures are handled according to the configured fail mode, with separate fail-open/fail-closed telemetry.
2. **Domain policy:** the worker checks the stored domain policy and can reschedule a task until the domain is eligible.
3. **Shared domain rate control:** Redis-backed pacing and concurrency control is requested before fetching.
4. **HTTP result handling:** non-success responses, fetch errors, empty bodies, and oversized bodies take separate paths.
5. **Content-type routing:** HTML, XML sitemap, feed XML, and unsupported content are distinguished using response headers, URL hints, and body sniffing.
6. **XML/feed processing:** sitemap and feed documents are parsed separately; discovered URLs are returned to Radar's frontier subject to link-production backpressure.
7. **HTML extraction:** only HTML content proceeds through the main-content extraction and quality pipeline.

The worker uses a configurable maximum response body size and records skips for unsupported content and oversized responses. XML discovery has bounded per-document enqueue limits: up to 200 entries for sitemap-index handling and up to 500 URLs for ordinary sitemap/feed discovery paths.

## Extraction and content filtering

The HTML extraction path in crawler/parsing/html_extractor.py is a multi-stage pipeline, not a plain text dump.

### 1. DOM cleanup and boilerplate pruning

The extractor removes structurally noisy elements such as:

- script, style, noscript
- nav, footer, header, aside
- form, iframe, svg, path

It also applies hidden-content pruning, domain-specific selectors, line-level cleanup, duplicate-line removal, and boilerplate heuristics. Positive and negative container hints use class names, IDs, ARIA roles, data attributes, and common terms associated with content, navigation, widgets, advertisements, subscriptions, and social sharing.

Domain context can retain fingerprints of repeated blocks from recent pages. A block whose fingerprint repeatedly appears on the same domain can be removed as likely site-wide boilerplate. This is a domain-context heuristic, not a universal semantic classifier.

### 2. Candidate block selection

Candidate containers include article, main, section, and div. Very short and link-heavy candidates are filtered before ranking.

The block feature vector includes:

- Text length, word count, and sentence count.
- Link-to-text ratio and punctuation ratio.
- Heading count and semantic tag prior.
- ARIA role and data-attribute hints.
- CTA-to-text ratio.
- Repeated class count and noisy-keyword hits.

The heuristic ranker scores candidates, normalizes candidate scores, and combines them with optional ML probabilities. The best candidates are selected (up to five), overlapping candidates are deduplicated, the survivors are restored to DOM order, and adjacent blocks may be merged based on DOM proximity.

### 3. Optional block ML backends

BlockRanker provides three model-backed inference options:

| Backend | Model format | Runtime |
|---|---|---|
| Logistic JSON | JSON intercept + feature weights | Lightweight Python inference |
| Torch | TorchScript .pt / .pth | PyTorch; CPU or CUDA |
| ONNX | .onnx | ONNX Runtime; CPU or CUDA provider when available |

The configured default is **heuristic-only** (use_ml_block_ranker: false). If ML is enabled but the model path, runtime, device, or model initialization is unavailable, the ranker falls back to heuristic extraction. CUDA initialization can fall back to CPU; model initialization failure can fall back to the heuristic backend.

When available, the block score uses configurable heuristic/ML weights (default heuristic 0.45, ML 0.55) and a configurable ML confidence threshold (default 0.55). The repository does not include trained model artifacts or a training/evaluation corpus; operators must supply a compatible model file to activate these paths.

### 4. Sentence-level noise filtering

After block selection and merging, the extractor can split the text into sentences and score likely noise using:

- Link ratio.
- Noisy-word ratio.
- Sentence length.
- Repetition ratio.

A logistic JSON sentence model can be enabled with environment configuration. The default is disabled; when the model is missing or cannot load, the sentence path records fallback and retains the rule-based cleanup behavior. The default sentence-noise threshold is 0.70.

### 5. Extraction outputs

The extraction result carries the selected text and links alongside canonical URL, title, meta description, link density, list statistics, block fingerprints, heuristic/ML/ensemble scores, sentence counts, extraction method, and ML-attempt/fallback indicators. These outputs feed the quality adapter and operational metrics.

## Quality and decision engine

The crawler's content decision engine is implemented in crawler/decisions/decision_engine.py. Its current decision version is **decision:v3**. The engine is deterministic and rule-based; it should be understood as an indexability/quality gate, not a query relevance ranker or a factuality detector.

### Feature construction

quality_adapter.py combines extraction output with content and language features from content_features.py.

| Feature family | Signals |
|---|---|
| Text volume | Visible text length, HTML length, text/HTML ratio, word count, longest paragraph/block |
| Lexical diversity | Unique-word ratio, most-common-word repetition penalty, short-word ratio |
| Structure | Link density, unordered-list count, linked-list-item ratio, title and meta-description lengths |
| Language/script | Persian/Arabic-block character ratio, token purity, script consistency, derived language confidence |
| Extraction reliability | Top block confidence, top-1/top-2 gap, confidence variance, selected block count |
| Model health | Extraction method, ML attempts, fallback count/rate, block-level heuristic and ML confidence |
| Abuse/noise | Non-linguistic character ratio, URL-pattern signals, repeated-keyword and link-heavy signals |

The language calculation is a **script-oriented heuristic**. It counts characters in the Arabic Unicode block used by Persian and related scripts; it is not a full language-identification model and does not reliably distinguish Persian from Arabic, Urdu, or mixed-language pages.

### Content score

The base content score is assembled from weighted, bounded signals and then clamped to 0–100:

| Signal | Contribution |
|---|---:|
| Word count | Up to +25 (word_count / 12) |
| Longest block | Up to +20 (longest_block / 20) |
| Low link density | Up to +18 ((1 - link_density) × 18) |
| Unique-word ratio | Up to +16 |
| Persian/Arabic-script character ratio | Up to +8 |
| Repetition penalty | Up to −24 |
| Excess unordered lists | Up to −10 |
| Linked list-item ratio | Up to −10 |
| Meta description | +5 for 70–180 chars; +2 for 20–69; −2 if absent |
| Page kind | −6 for list pages; −15 for feeds |

This is a heuristic score, not a learned probability. It does not evaluate factual correctness, expertise, author reputation, source authority, or semantic relevance to a search query.

### Quality classes and hard gates

The engine assigns one of three classes:

- **HIGH:** score at least 90, provided no hard-low, extraction-confidence, spam, or language gate downgrades it.
- **MEDIUM:** score at least 22 when hard-low rules do not apply.
- **LOW:** score below 22 or any applicable hard-low / critical gate.

Hard-low conditions include any of:

- Feed page.
- Fewer than 80 words.
- Longest block shorter than 120 characters.
- Link density above 0.70.
- Repetition penalty above 0.75.

If extraction confidence is present and the top confidence is below 0.62, the top-1/top-2 gap is below 0.08, or confidence variance is below 0.002, a HIGH result is downgraded to MEDIUM. This is a conservative extraction-confidence check; it does not prove that the extraction is correct.

### Spam scoring and flags

Spam diagnostics add bounded penalties for several explainable patterns:

- **Keyword repetition abuse:** repetition penalty at least 0.22 or unique-word ratio at most 0.28.
- **Anchor-to-body ratio high:** link density at least 0.55 or linked list-item ratio at least 0.65.
- **Non-linguistic character ratio high:** ratio at least 0.22.
- **URL pattern abuse:** repeated search/tag/category/page path patterns or multiple pagination/sort/filter/tracking query signals.

The spam score is clamped to 0–100. The spam gate triggers at **45** or when either critical flag (url_spam_pattern_abuse, keyword_repetition_abuse) is present. A triggered spam gate forces LOW quality. Flags and component scores are returned with the decision for inspection.

### Language gate and final indexability decision

The language confidence formula is:

~~~text
0.50 × Persian/Arabic-script character ratio
+ 0.30 × language token purity
+ 0.20 × script consistency
~~~

The default minimum confidence is **0.35**. The default policy is downgrade: a language-gate failure downgrades HIGH → MEDIUM → LOW. The alternative skip policy sets skip_indexing directly. LOW quality is not indexable by default.

The final decision includes the decision version, content quality, content score, spam score and flags, language signals, language policy, page kind, gate outcomes, and skip_indexing.

> **Calibration warning:** thresholds and weights are hand-authored heuristics. Repository reports recommend building a judged Persian corpus and calibrating thresholds against real pages. They should not be presented as statistically validated quality probabilities.

## Duplicate detection

Duplicate checks run after extraction and before the final persistence/quality outcome is recorded.

### Exact duplicate

- Text is lowercased and tokenized into Unicode word tokens.
- Canonical tokens are joined with spaces.
- SHA-256 is calculated over the canonicalized text.
- The worker searches a bounded recent candidate window for a matching page under the same domain/source context.

### Near duplicate

- Text is tokenized into word tokens.
- Three-word shingles are generated by default.
- Each shingle is hashed with 64-bit BLAKE2b.
- A 64-bit SimHash fingerprint is assembled from the weighted bit votes.
- Similarity is computed from Hamming distance:

~~~text
similarity = 1 - (Hamming distance / 64)
~~~

The default near-duplicate threshold is **0.92** and can be changed with NEAR_DUP_THRESHOLD / crawler configuration. Exact and near-duplicate outcomes are persisted as metadata, associated with the matching page where available, and counted separately in metrics. A duplicate causes the document to be treated as not useful for indexing.

This is crawler-side candidate comparison over stored recent metadata; it is not a global, query-time duplicate-collapse feature in a user-facing search engine.

## Queues, rate control, and backpressure

These mechanisms solve different problems and should not be conflated.

### PostgreSQL frontier — active crawl queue

The current crawler entry point constructs RadarQueueManager and reads Radar's PostgreSQL frontier. The manager supports scheduled-task dequeue, task completion/failure, retry/reschedule, terminal failure, scheduled-count inspection, and link-production pause checks. This is the active crawl task path.

### Redis Streams adapter — separate implementation

crawler/queues/redis_streams_queue_adapter.py and CrawlTaskMessage implement a Redis Streams adapter with:

- Idempotent consumer-group creation.
- XADD enqueue and XREADGROUP consumption.
- Explicit XACK acknowledgement.
- Stale pending-message recovery with XAUTOCLAIM.
- Poison-payload isolation.
- Dead-letter stream transfer with original stream/message metadata.

The adapter has unit tests, but it is **not wired into the current main.py worker queue**. It must not be described as the active production queue or as a completed Radar-to-Redis migration.

### Redis-backed per-domain rate limiter

Workers instantiate DomainRateLimiter, which uses Redis and an atomic Lua acquisition script to coordinate domain-level state across workers:

- Minimum request interval derived from default delay, robots crawl-delay, and latency-based delay.
- Per-domain in-flight request semaphore with expiring leases.
- Next-allowed timestamp, backoff, and pause state.
- Response-aware latency throttling and recovery.
- Error-window circuit pause for domains with sustained failures.
- Metrics for rate-limit hits and applied delays.

If the Redis package or connection is unavailable, the limiter logs a warning and **bypasses centralized rate limiting** for that process. This graceful degradation preserves crawler availability but removes the shared cross-worker guarantee; it is not equivalent to a healthy Redis-backed deployment.

### Backpressure and adaptive concurrency

Two control loops are present:

1. **Worker-local backpressure:** scheduled frontier lag selects normal, soft, hard, or fail-safe pacing. Default lag thresholds are 200, 1,000, and 3,000 scheduled tasks, with default sleeps of 0.5, 2, and 5 seconds. These values are configurable.
2. **Worker-pool supervisor:** the main process periodically compares queue lag and maximum observed worker p95 latency, then scales the number of workers between configured minimum and maximum bounds. Defaults include a 5-second check interval, 20-second cooldown, scale-up lag threshold 200, scale-down lag threshold 20, and latency thresholds of 1.2s / 2.5s.

Within each worker, a rolling latency window also adjusts a target-concurrency factor. That factor affects pacing; it is not a distributed cluster scheduler.

## Observability and monitoring

Jooya includes instrumentation at worker, fetch, extraction, content-quality, queue, startup, and indexing layers.

### Crawler metrics

The metrics server is exposed at **/metrics on port 8000** by the crawler process. The metric families include:

| Area | Representative metrics |
|---|---|
| Worker lifecycle | jooya_worker_processed_total, jooya_worker_failed_total, jooya_worker_active |
| HTTP fetch | jooya_requests_total, jooya_failed_requests_total, jooya_request_latency_seconds, jooya_crawled_pages_total |
| Response handling | jooya_skipped_non_html_total, jooya_skipped_large_bodies_total, XML discovered/processed counters |
| Robots and domain policy | jooya_robots_skipped_total, fail-open/fail-closed counters, robots fetch errors, domain rate-limit hits and delay histograms |
| Useful content and dedup | jooya_unique_useful_docs_total, jooya_useful_docs_per_day, jooya_processed_docs_total, exact/near/total duplicate counters and ratios |
| Quality and language | jooya_content_quality_distribution_total, jooya_indexability_ratio, jooya_language_confidence, average content length |
| Extraction health | Text/HTML ratio, sentence-drop rate, ML attempts and fallback counters |
| Queue and startup | jooya_queue_pending, startup mode, schema readiness, degraded duration |
| Backpressure and adaptive pacing | jooya_backpressure_level, jooya_target_concurrency, jooya_latency_p95_seconds |

The indexer separately exposes jooya_opensearch_index_success_total, jooya_opensearch_index_retry_total, jooya_opensearch_index_failure_total, jooya_opensearch_indexer_queue_lag, and jooya_opensearch_indexer_batch_latency_seconds when run with its metrics server enabled.

### Dashboards, alerts, and log collection

- A Grafana dashboard definition is checked in at [jooya_content_observability_dashboard.json](services/JooyaCrawler/crawler/monitoring/granfa/jooya_content_observability_dashboard.json). Its standard operational panels cover queue lag, throughput, and error rate, with additional content/extraction panels.
- Prometheus configuration is in [monitoring/prometheus/prometheus.yml](monitoring/prometheus/prometheus.yml), with alert rules in [jooya-slo-alerts.yml](monitoring/prometheus/rules/jooya-slo-alerts.yml).
- Loki configuration and Promtail collection settings are in monitoring/loki/ and monitoring/promtail/.
- Structured logs carry task and correlation context; the data contract explicitly prohibits high-cardinality correlation IDs as metric labels.

### Important scrape-coverage limitation

The checked-in Prometheus scrape configuration currently targets **only crawler:8000/metrics**. Some checked-in alert rules refer to Radar API and standalone indexer metrics, but those services are not configured as scrape targets in that Prometheus file. The indexer metrics exist when the indexer is run separately; their existence does not mean they are currently collected by the bundled Prometheus configuration.

Similarly, the presence of a dashboard JSON or alert rule is not proof that the dashboard is provisioned in a running Grafana instance or that the alert is firing. Validate scrape targets, dashboard provisioning, and alert evaluation in the actual deployment.

## Indexing and Persian search components

Jooya contains several search-related building blocks. They are useful, but they are not currently a complete search product.

### OpenSearch indexer

services/opensearch_indexer.py is a standalone indexing process with an injectable QueueConsumer contract.

Implemented behavior:

- Reads JSONL records from a file or stdin through the configured default adapter.
- Extracts document payloads and derives deterministic document IDs.
- Sends bulk upsert requests to OpenSearch.
- Retries transient failures (including common timeout, conflict, rate-limit, and server-error statuses) with bounded exponential backoff.
- Separates successful, retryable, and non-retryable bulk items.
- Writes exhausted or non-retryable messages to a dead-letter JSONL path.
- Exposes counters, queue-lag gauge, and batch-latency histogram.

The queue contract is injectable, but the configured runtime adapter is JSONL/stdin. The crawler Redis Streams adapter described above is not automatically used by this indexer. The indexer is not included as a service in the checked-in Compose stack.

### Persian OpenSearch mapping

services/JooyaSearch/mapping/mapping.json defines a Persian-oriented index mapping, including:

- A custom Persian analyzer with character normalization, standard tokenization, lowercase, Persian stop-word handling, synonym filtering, and stemming.
- An exact-oriented analyzer for phrase/exact matching.
- An autocomplete analyzer based on edge n-grams.
- A shingle analyzer for phrase-oriented suggestions.
- Multi-fields for title/content-style retrieval and keyword-oriented fields.
- Typed metadata fields for quality, language, duplicate/indexability, and timestamps.

The mapping is a checked-in configuration artifact; the repository does not demonstrate a live index deployment with real corpus, production analyzer validation, or relevance evaluation.

### Persian synonym builder

services/JooyaSearch/synonym_builder/ is a separate offline pipeline:

1. Load synonym groups from configured sources.
2. Normalize Persian/Arabic orthography and token forms.
3. Merge connected synonym groups using a path-compressed, rank-based Union-Find structure.
4. Export merged groups as TXT, JSON, and CSV, and write source/timing statistics.

The available extractors include:

- **FarsNet:** LMF/XML and TSV input, with part-of-speech mapping and definitions.
- **CSV:** user-supplied CSV/JSON lexicon files.
- **Wikipedia:** API-based title/redirect-related extraction.
- **Technology:** built-in technical synonym groups plus external JSON additions.

Normalization handles Arabic-to-Persian character substitutions, diacritics, Arabic/Persian digits, tatweel, control/zero-width characters, whitespace, and ZWNJ variants. The merger uses normalized lookup keys and Union-Find to combine overlapping groups. The generated synonym files are artifacts for downstream use; this builder is not automatically invoked by the crawler or the OpenSearch indexer.

### Search guide versus live retrieval

[docs/search_guide.md](docs/search_guide.md) contains OpenSearch query patterns and design guidance for BM25, exact/phrase matching, autocomplete, spelling suggestions, multi-field retrieval, analyzers, and function-score examples. These examples describe how a search layer could query the configured mapping. They are not evidence of a deployed Search API, query parser, production ranking formula, or measured search relevance.

No end-user search API or complete crawler-to-indexer-to-query integration was verified in the current repository. Content quality scores are document hygiene signals; they do not replace query-document relevance scoring.

## Website Analysis workflow

Radar also includes a bounded **Analysis Run** workflow. It is separate from the continuously scheduled JooyaCrawler pipeline.

### Scope and safety boundaries

- Accepts public HTTP(S) URLs.
- Restricts analysis to the submitted site's host/port scope.
- Checks DNS results and rejects private, local, reserved, and non-public destinations.
- Re-checks same-site redirects.
- Limits response bodies to 2 MiB.
- Analyzes at most 10 pages per run.
- Preserves partial run results when individual pages fail.

DNS checks reduce SSRF exposure, but DNS rebinding cannot be completely eliminated without network-level resolver pinning and egress controls.

### Captured signals and scoring

The analysis workflow captures title, meta description, language, canonical/robots metadata, H1 count, visible word count, headings, links, and Persian/Arabic-script character counts.

The deterministic scoring implementation defines:

- SEO basics checks for title presence/length, meta-description presence, and exactly one H1.
- Persian-script presence as a content signal.
- Internal-link signals and inbound links among successfully analyzed pages.
- Category scores based on passed observed checks.
- Overall score weights of 60% SEO, 20% Persian-script signal, and 20% internal links, with unavailable categories renormalized over observed categories.
- Findings with stable codes, severity, affected URL, evidence, and recommended action.
- Page and rule coverage, with failed pages excluded from quality scoring rather than treated as zero-quality pages.

These are explainable exhibition/audit heuristics. They are not search-engine rankings, a complete SEO audit, or a general measure of website quality. The UI provides a browser print view that can be saved as PDF; the report is not generated as a server-side PDF document.

## Configuration reference

The crawler loads YAML defaults from crawler/config/config.yaml and environment overrides through its configuration loader. The table below highlights the primary operational and algorithmic controls.

| Setting | Default | Effect |
|---|---:|---|
| MAX_DEPTH / max_depth | unset | Optional maximum crawl depth |
| MAX_PAGES / max_pages | unset | Optional page cap |
| WORKERS / crawler_workers | 5 | Initial worker count |
| QUEUE_POOL_MIN_SIZE / queue_pool_min_size | 1 | PostgreSQL pool minimum |
| QUEUE_POOL_MAX_SIZE / queue_pool_max_size | 10 | PostgreSQL pool maximum |
| CRAWLER_STARTUP_MODE | strict | strict or degraded schema-readiness behavior |
| USE_ML_BLOCK_RANKER / use_ml_block_ranker | false | Enable optional block-model inference |
| ML_MODEL_PATH / ml_model_path | unset | External block-model artifact |
| INFERENCE_BACKEND | auto | logistic_json, torch, onnx, or heuristic resolution |
| DEVICE_PREFERENCE | auto | CPU/CUDA preference |
| ENABLE_CUDA | true | Allow CUDA selection when supported |
| ML_THRESHOLD / ml_threshold | 0.55 | Minimum block-model probability used in candidate selection |
| ENSEMBLE_HEURISTIC_WEIGHT | 0.45 | Heuristic component weight |
| ENSEMBLE_ML_WEIGHT | 0.55 | ML component weight |
| USE_ML_SENTENCE_RANKER | false | Enable optional sentence noise model |
| SENTENCE_ML_MODEL_PATH | unset | Sentence-model JSON artifact |
| SENTENCE_ML_THRESHOLD | 0.70 | Sentence noise cutoff |
| LANGUAGE_PURITY_MIN_CONFIDENCE | 0.35 | Language/script gate threshold |
| LANGUAGE_POLICY_MODE | downgrade | downgrade or skip |
| NEAR_DUP_THRESHOLD | 0.92 | SimHash similarity threshold |
| LAG_SOFT_LIMIT | 200 | Soft backpressure lag threshold |
| LAG_HARD_LIMIT | 1,000 | Hard backpressure lag threshold |
| LAG_FAILSAFE_LIMIT | 3,000 | Fail-safe backpressure lag threshold |
| BACKPRESSURE_SOFT_SLEEP_SECONDS | 0.5 | Soft pacing delay |
| BACKPRESSURE_HARD_SLEEP_SECONDS | 2.0 | Hard pacing delay |
| BACKPRESSURE_FAILSAFE_SLEEP_SECONDS | 5.0 | Fail-safe pacing delay |
| DOMAIN_RATE_LIMIT_DEFAULT_DELAY_SECONDS | 1.0 | Minimum default per-domain delay |
| DOMAIN_RATE_LIMIT_MAX_CONCURRENCY | 3 | Maximum in-flight requests per domain |

Additional domain-circuit controls are read from the environment, including DOMAIN_CIRCUIT_WINDOW_SECONDS, DOMAIN_CIRCUIT_MIN_REQUESTS, DOMAIN_CIRCUIT_ERROR_RATIO, DOMAIN_CIRCUIT_PAUSE_SECONDS, DOMAIN_BACKOFF_SUCCESS_RESET_THRESHOLD, and latency throttle/recovery thresholds. Worker-pool scaling controls include MIN_WORKERS, MAX_WORKERS, SCALE_CHECK_INTERVAL_SECONDS, SCALE_COOLDOWN_SECONDS, LAG_SCALE_UP_THRESHOLD, LAG_SCALE_DOWN_THRESHOLD, LATENCY_SCALE_UP_THRESHOLD, and LATENCY_SCALE_DOWN_THRESHOLD.

The indexer has its own environment configuration for OpenSearch URL/credentials/TLS verification, index name, batch size, polling and flush intervals, retry limits/backoff, metrics port, JSONL input path, and DLQ path. See IndexerConfig.from_env() in [services/opensearch_indexer.py](services/opensearch_indexer.py).

## Storage model

| Store | Responsibility |
|---|---|
| **PostgreSQL** | Radar sources, canonical frontier and scheduling state, robots state, crawler execution metadata, page metadata/analytics, and versioned page decisions |
| **MongoDB** | Raw HTML/content artifacts, parsed text and extraction metadata, and domain-level repeated-block fingerprint context |
| **Redis** | Shared per-domain rate-limit state; also present in Compose for related service support |
| **OpenSearch** | Search index infrastructure and mapping; indexer is a separate process and no live end-to-end query service is established |

The exact schema and ownership boundaries evolve through Radar Alembic migrations and crawler storage models. The [data contract](data_contract.md) remains the reference for cross-service writes.

## Local infrastructure and production boundaries

The reference Compose file is core/docker-compose.yml. It includes PostgreSQL, MongoDB, Redis, Radar API, Radar UI, JooyaCrawler, Prometheus, Loki, Promtail, Grafana, OpenSearch, and OpenSearch Dashboards.

Treat it as a **development/reference stack**, not a production high-availability deployment:

- Published service ports are bound to localhost.
- OpenSearch is configured as a single node with its security plugin disabled.
- Redis is a single instance.
- The standalone OpenSearch Indexer is not included as a Compose service.
- The crawler Redis Streams adapter is not the active PostgreSQL-frontier worker path.
- Prometheus currently scrapes only the crawler target; API/indexer alert expressions require additional scrape-target configuration before they can be relied upon.
- Loki uses a simple local configuration; it is not a replicated, authenticated production log cluster.

### Production startup requirements

The [production-readiness runbook](docs/ops/production-readiness-runbook.md) specifies, among other items:

- A high-entropy JWT_SECRET_KEY of at least 32 characters.
- RATE_LIMIT_BACKEND=redis and REDIS_URL for production Radar API rate limiting.
- Injected Grafana credentials rather than default credentials.
- CRAWLER_AUTO_INIT_SCHEMA=false in production, with Alembic migrations applied before workers start.
- High-availability and backup/restore arrangements for PostgreSQL, MongoDB, OpenSearch, and Redis.

The runbook's availability, search-freshness, and crawler-durability figures are **targets**, not measured SLO performance.

## Verification and known limitations

Repository reports provide useful historical snapshots, but they are not a substitute for running the current code and deployment:

- The crawler has extensive unit coverage for parsing, quality decisions, worker behavior, rate limiting, Redis Streams adapter behavior, and error resilience.
- A July 2026 system audit recorded 156 crawler tests passing at that point. A December 2026 Analysis Run scoring report recorded 22 focused tests passing and a historical full-suite result of 93 passed / 3 failed for that workstream snapshot.
- Those reports are point-in-time evidence. No claim is made here that the complete current repository test suite or a live multi-service deployment was executed while preparing this README.
- Optional ML model paths are implemented, but no trained block/sentence model artifacts or validated Persian evaluation corpus are included.
- Content-quality thresholds have not been shown to be calibrated against a representative human-judged corpus.
- Persian script heuristics do not constitute robust language identification.
- Search query examples and OpenSearch mappings do not constitute a running search API or measured relevance system.
- Indexer ingestion defaults to JSONL/stdin; a production broker adapter and verified crawler-to-indexer handoff remain integration work.
- The Redis Streams task adapter exists but is not the active queue in the current worker entry point.
- Prometheus scrape coverage does not yet include all services referenced by the checked-in alert rules.
- Production HA, backup restoration, security hardening, and end-to-end SLO verification require deployment-level validation.

The most important distinction is between **document quality/indexability** and **search relevance**. Jooya has a substantive crawler-side pipeline for producing cleaner candidate documents. A high-quality search result experience additionally needs a connected indexing pipeline, query service, relevance ranking, authority/freshness signals, duplicate collapsing, judged evaluation queries, and feedback telemetry.

## Repository map

| Path | Contents |
|---|---|
| services/jooya_radar/ | Radar API, domain services, repositories, scheduler workers, migrations, tests |
| services/JooyaCrawler/crawler/ | Worker runtime, parsing, extraction, decision engine, queues, storage, replay, metrics |
| services/jooya_radar_ui/ | React/TypeScript operator dashboard |
| services/JooyaSearch/mapping/ | OpenSearch index mapping and Persian analyzers |
| services/JooyaSearch/synonym_builder/ | Offline Persian synonym extraction and merging pipeline |
| services/opensearch_indexer.py | Standalone bulk indexer |
| monitoring/ | Prometheus, alert rules, Loki, and Promtail configuration |
| core/docker-compose.yml | Local/reference multi-service stack |
| contracts/ | Versioned API contract |
| docs/ | Search guide and production-readiness runbook |
| reports/ | Historical implementation, audit, testing, and readiness reports |

## Further documentation

- [Radar ↔ Crawler data contract](data_contract.md)
- [OpenSearch and Persian search guide](docs/search_guide.md)
- [Production-readiness runbook](docs/ops/production-readiness-runbook.md)
- [Crawler's own technical overview](services/JooyaCrawler/README.md)
- [Grafana content observability dashboard definition](services/JooyaCrawler/crawler/monitoring/granfa/jooya_content_observability_dashboard.json)
- [Crawler content-filter layers audit](reports/ContentFilterLayersReport-2026-07-13-11-43-35.md)
- [Quality and search-system audit](reports/QualitySearchSystemAuditReport-2026-07-13-10-53-13.md)
- [System intelligence maturity assessment](reports/SystemIntelligenceMaturityReport-2026-07-13-10-05-24.md)

---

Jooya separates crawl policy, crawl execution, content extraction, document-quality decisions, and search infrastructure so each layer can be inspected and evolved independently. Its strongest implemented intelligence today is the crawler-side combination of structural extraction, heuristic quality/spam/language gates, duplicate detection, and operational feedback—not a claim that a complete production search engine is already connected.

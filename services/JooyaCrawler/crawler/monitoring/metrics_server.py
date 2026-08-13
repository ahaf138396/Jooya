from aiohttp import web
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    generate_latest,
    Counter,
    Gauge,
    Histogram,
)

# -------------------------
# Worker-Level Metrics
# -------------------------

# تعداد صفحات پردازش شده موفق
WORKER_PROCESSED = Counter(
    "jooya_worker_processed_total",
    "Successfully processed pages",
    ["worker_id"],
)

# تعداد خطاها
WORKER_FAILED = Counter(
    "jooya_worker_failed_total",
    "Failed page processing",
    ["worker_id"],
)

# Worker فعال (1 یعنی فعال)
WORKER_ACTIVE = Gauge(
    "jooya_worker_active",
    "Worker active state",
    ["worker_id"],
)

# -------------------------
# Request Metrics (Optional)
# -------------------------

REQUEST_COUNT = Counter(
    "jooya_requests_total",
    "Total HTTP requests",
    ["worker"]
)

FAILED_REQUESTS = Counter(
    "jooya_failed_requests_total",
    "Failed HTTP requests",
    ["worker"]
)

ERROR_RATE_RATIO = Gauge(
    "jooya_error_rate_ratio",
    "Directly computed error ratio in [0,1] for alerting and dashboards",
)

SKIPPED_NON_HTML = Counter(
    "jooya_skipped_non_html_total",
    "Skipped responses because of non-HTML content types",
    ["worker"],
)

XML_DOCUMENT_DISCOVERED = Counter(
    "jooya_xml_documents_discovered_total",
    "Fetched XML/feed documents discovered by content-type",
    ["worker", "document_kind"],
)

XML_DOCUMENT_PROCESSED = Counter(
    "jooya_xml_documents_processed_total",
    "Successfully processed XML/feed documents",
    ["worker", "document_kind"],
)

SKIPPED_LARGE_BODIES = Counter(
    "jooya_skipped_large_bodies_total",
    "Skipped responses because body exceeds configured limit",
    ["worker"],
)

CRAWLED_PAGES = Counter(
    "jooya_crawled_pages_total",
    "Successfully crawled pages",
    ["worker"]
)

REQUEST_LATENCY = Histogram(
    "jooya_request_latency_seconds",
    "Time to fetch a page",
    ["worker"]
)

ROBOTS_SKIPPED = Counter(
    "jooya_robots_skipped_total",
    "URLs skipped due to robots.txt disallow rules",
    ["worker"]
)

CRAWLER_RATE_LIMIT_HITS = Counter(
    "crawler_rate_limit_hits_total",
    "Crawler requests delayed or paused by per-domain rate controls",
    ["worker", "reason"],
)

CRAWLER_DOMAIN_DELAY_SECONDS = Histogram(
    "crawler_domain_delay_seconds",
    "Delay seconds applied before requeueing a domain-limited crawler task",
    ["worker", "reason"],
    buckets=(1, 5, 10, 30, 60, 300, 600, 1800, 3600),
)


ROBOTS_FAIL_OPEN = Counter(
    "jooya_robots_fail_open_total",
    "Robots checks allowed due to fail-open policy",
    ["mode"],
)

ROBOTS_FAIL_CLOSED = Counter(
    "jooya_robots_fail_closed_total",
    "Robots checks denied due to fail-closed policy",
    ["mode"],
)

ROBOTS_FETCH_ERRORS = Counter(
    "jooya_robots_fetch_errors_total",
    "Errors while fetching robots.txt",
)


SKIPPED_LINKS = Counter(
    "jooya_skipped_links_total",
    "Links not enqueued due to policy constraints",
    ["reason"],
)
# -------------------------
# Content Value Metrics
# -------------------------

UNIQUE_USEFUL_DOCS = Counter(
    "jooya_unique_useful_docs_total",
    "Unique and useful documents grouped by low-cardinality source/domain buckets",
    ["source", "domain_bucket"],
)

USEFUL_DOCS_PER_DAY = Counter(
    "jooya_useful_docs_per_day",
    "Useful (non-duplicate + indexable) documents per day",
    ["source", "domain_bucket"],
)

PROCESSED_DOCS = Counter(
    "jooya_processed_docs_total",
    "Total successfully processed HTML documents for ratio denominators",
    ["source", "domain_bucket"],
)

DUPLICATE_DOCS = Counter(
    "jooya_duplicate_docs_total",
    "Total duplicate documents (exact or near)",
    ["source", "domain_bucket"],
)

EXACT_DUPLICATES = Counter(
    "jooya_exact_duplicates_total",
    "Documents flagged as exact duplicate",
    ["source", "domain_bucket"],
)

NEAR_DUPLICATES = Counter(
    "jooya_near_duplicates_total",
    "Documents flagged as near duplicate",
    ["source", "domain_bucket"],
)

INDEXABILITY_RATIO = Gauge(
    "jooya_indexability_ratio",
    "Rolling indexability signal (1=indexable, 0=skip_indexing)",
    ["source", "domain_bucket"],
)

DUPLICATE_RATIO = Gauge(
    "jooya_duplicate_ratio",
    "Rolling duplicate signal (1=duplicate, 0=non-duplicate)",
    ["source", "domain_bucket"],
)

AVG_CONTENT_LENGTH = Gauge(
    "jooya_avg_content_length",
    "Rolling average extracted text length",
    ["source", "domain_bucket"],
)

LANGUAGE_CONFIDENCE = Histogram(
    "jooya_language_confidence",
    "Language confidence signal derived from quality features",
    ["source", "domain_bucket"],
    buckets=(0.0, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.9, 1.0),
)

FRESH_DOCS = Counter(
    "jooya_fresh_docs_total",
    "Processed documents by freshness age bucket",
    ["age_bucket"],
)

CONTENT_QUALITY_DISTRIBUTION = Counter(
    "jooya_content_quality_distribution_total",
    "Distribution of decided content quality grades",
    ["quality"],
)

# -------------------------
# Queue Metrics
# -------------------------

QUEUE_PENDING = Gauge(
    "jooya_queue_pending",
    "Number of URLs waiting in queue"
)

STARTUP_MODE = Gauge(
    "jooya_crawler_startup_mode",
    "Crawler startup mode selected at boot (1 for active mode label)",
    ["mode"],
)

SCHEMA_READY = Gauge(
    "jooya_crawler_schema_ready",
    "Radar frontier schema readiness (1=ready, 0=not ready)",
)

DEGRADED_DURATION_SECONDS = Gauge(
    "jooya_crawler_degraded_duration_seconds",
    "Seconds spent in degraded startup while waiting for Radar schema readiness",
)


BACKPRESSURE_LEVEL = Gauge(
    "jooya_backpressure_level",
    "Backpressure level derived from queue lag (0=normal, 1=soft, 2=hard, 3=failsafe)",
)

TARGET_CONCURRENCY = Gauge(
    "jooya_target_concurrency",
    "Adaptive target concurrency per worker (1.0=full speed, <1.0 throttled)",
    ["worker"],
)

LATENCY_P95 = Gauge(
    "jooya_latency_p95_seconds",
    "Rolling p95 request latency in seconds per worker",
    ["worker"],
)

EXTRACTION_TEXT_HTML_RATIO = Histogram(
    "jooya_extraction_text_html_ratio",
    "Ratio of extracted text length to HTML length",
    ["worker"],
    buckets=(0.0, 0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0),
)

EXTRACTION_SENTENCE_DROP_RATE = Histogram(
    "jooya_extraction_sentence_drop_rate",
    "Share of candidate sentences removed by sentence ranking",
    ["worker"],
    buckets=(0.0, 0.05, 0.1, 0.2, 0.35, 0.5, 0.7, 0.9, 1.0),
)

EXTRACTION_ML_ATTEMPTS = Counter(
    "jooya_extraction_ml_attempts_total",
    "Total ML-assisted extraction attempts",
    ["worker", "component"],
)

EXTRACTION_ML_FALLBACKS = Counter(
    "jooya_extraction_ml_fallbacks_total",
    "Total ML extraction fallbacks to heuristic/rule logic",
    ["worker", "component"],
)


# -------------------------
# /metrics endpoint
# -------------------------

async def metrics_handler(request):
    data = generate_latest()

    # محتوا فقط باید بدون charset باشد
    ctype = CONTENT_TYPE_LATEST.split(";")[0]

    return web.Response(
        body=data,
        content_type=ctype
    )


async def start_metrics_server(port=8000):
    app = web.Application()
    app.router.add_get("/metrics", metrics_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    return runner, site

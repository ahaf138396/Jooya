import asyncio
import hashlib
import inspect
import os
import time
from collections import defaultdict
from collections import deque
from datetime import datetime, timedelta, timezone
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse
import httpx
from loguru import logger
from tortoise.exceptions import ConfigurationError, IntegrityError, OperationalError
from tortoise.transactions import in_transaction

# Import newly refactored modules
from crawler.parsing.domain_profiles import get_domain_prune_profile
from crawler.parsing.html_extractor import process_page_sync, ExtractionResult, ParserDomainContext
from crawler.parsing.quality_adapter import build_quality_features
from crawler.parsing.page_detector import detect_page_kind, PageKind
from crawler.parsing.feed_detection import looks_like_feed
from crawler.parsing.near_dedup import hash_canonical_text, simhash64, simhash_similarity
from crawler.parsing.xml_sitemap_parser import parse_xml_document
from crawler.decisions.decision_engine import make_page_decision
from crawler.storage.models.page_decision_model import PageDecision
from crawler.storage.radar_queue_manager import (
    FrontierTask,
    RadarQueueManager,
    TASK_KIND_PAGE,
    TASK_KIND_SITEMAP_INDEX,
    TASK_KIND_SITEMAP_URLSET,
)
from crawler.storage.mongo.mongo_storage_manager import MongoStorageManager
from crawler.utils.config_loader import load_config
from crawler.utils.url_utils import get_domain
from crawler.utils.robots import RobotsFailMode, RobotsHandler, RobotsReason
from crawler.utils.domain_rate_limiter import DomainRateLimiter
from crawler.utils.filters import is_valid_link

# Models
from crawler.storage.models.page_model import CrawledPage
from crawler.storage.models.outbound_link_model import OutboundLink
from crawler.storage.models.page_metadata_model import PageMetadata, PageMetadataAnalytics
from crawler.storage.models.crawl_error_log_model import CrawlErrorLog
from crawler.storage.models.domain_crawl_policy_model import DomainCrawlPolicy
from crawler.storage.postgres.domain_policy_repo import register_successful_fetch

# Metrics
from crawler.monitoring.metrics_server import (
    AVG_CONTENT_LENGTH,
    CRAWLED_PAGES,
    DUPLICATE_DOCS,
    DUPLICATE_RATIO,
    EXACT_DUPLICATES,
    INDEXABILITY_RATIO,
    LANGUAGE_CONFIDENCE,
    NEAR_DUPLICATES,
    PROCESSED_DOCS,
    REQUEST_LATENCY,
    SKIPPED_LARGE_BODIES,
    SKIPPED_NON_HTML,
    EXTRACTION_TEXT_HTML_RATIO,
    EXTRACTION_SENTENCE_DROP_RATE,
    EXTRACTION_ML_ATTEMPTS,
    EXTRACTION_ML_FALLBACKS,
    XML_DOCUMENT_DISCOVERED,
    XML_DOCUMENT_PROCESSED,
    ROBOTS_FAIL_CLOSED,
    ROBOTS_FAIL_OPEN,
    ROBOTS_SKIPPED,
    UNIQUE_USEFUL_DOCS,
    USEFUL_DOCS_PER_DAY,
    BACKPRESSURE_LEVEL,
    LATENCY_P95,
    TARGET_CONCURRENCY,
    CRAWLER_RATE_LIMIT_HITS,
    CRAWLER_DOMAIN_DELAY_SECONDS,
)

# Global Executor (Ideally initialize this in main.py and pass to workers)
# For now, we define it at module level, but ensure main protection

_PROCESS_POOL: Optional[ProcessPoolExecutor] = None
_PROCESS_POOL_SHUTDOWN = False
_GPU_INFERENCE_POOL: Optional[ThreadPoolExecutor] = None
_GPU_INFERENCE_POOL_SHUTDOWN = False
_GPU_INFERENCE_SEMAPHORE: Optional[asyncio.Semaphore] = None
DEFAULT_MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024
LATENCY_WINDOW_SIZE = 100
LATENCY_P95_THRESHOLD_SECONDS = 2.0
LATENCY_RECOVERY_THRESHOLD_SECONDS = 1.2
CONCURRENCY_MIN_SCALE = 0.4
CONCURRENCY_STEP_DOWN = 0.2
CONCURRENCY_STEP_UP = 0.1


def _load_max_download_bytes() -> int:
    raw_max_download_bytes = os.getenv("MAX_DOWNLOAD_BYTES")
    raw_max_download_mb = os.getenv("MAX_DOWNLOAD_MB")

    if raw_max_download_bytes:
        try:
            max_download_bytes = int(raw_max_download_bytes)
            if max_download_bytes > 0:
                return max_download_bytes
            logger.warning(
                f"Invalid MAX_DOWNLOAD_BYTES={raw_max_download_bytes!r}. "
                f"Value must be a positive integer; falling back to default "
                f"{DEFAULT_MAX_DOWNLOAD_BYTES} bytes."
            )
        except ValueError:
            logger.warning(
                f"Invalid MAX_DOWNLOAD_BYTES={raw_max_download_bytes!r}. "
                f"Value must be a positive integer; falling back to default "
                f"{DEFAULT_MAX_DOWNLOAD_BYTES} bytes."
            )
        return DEFAULT_MAX_DOWNLOAD_BYTES

    if raw_max_download_mb:
        try:
            max_download_mb = float(raw_max_download_mb)
            if max_download_mb > 0:
                return int(max_download_mb * 1024 * 1024)
            logger.warning(
                f"Invalid MAX_DOWNLOAD_MB={raw_max_download_mb!r}. "
                f"Value must be a positive number; falling back to default "
                f"{DEFAULT_MAX_DOWNLOAD_BYTES} bytes."
            )
        except ValueError:
            logger.warning(
                f"Invalid MAX_DOWNLOAD_MB={raw_max_download_mb!r}. "
                f"Value must be a positive number; falling back to default "
                f"{DEFAULT_MAX_DOWNLOAD_BYTES} bytes."
            )
        return DEFAULT_MAX_DOWNLOAD_BYTES

    return DEFAULT_MAX_DOWNLOAD_BYTES


MAX_DOWNLOAD_BYTES = _load_max_download_bytes()
DOMAIN_FP_RECENT_WINDOW = int(os.getenv("DOMAIN_FP_RECENT_WINDOW", "20"))
DOMAIN_FP_REPEAT_THRESHOLD = int(os.getenv("DOMAIN_FP_REPEAT_THRESHOLD", "4"))
DOMAIN_FP_MIN_TEXT_LENGTH = int(os.getenv("DOMAIN_FP_MIN_TEXT_LENGTH", "120"))
DUPLICATE_RECENT_WINDOW = int(os.getenv("DUPLICATE_RECENT_WINDOW", "80"))
NEAR_DUP_RECENT_WINDOW = int(os.getenv("NEAR_DUP_RECENT_WINDOW", "40"))
DEFAULT_NEAR_DUP_THRESHOLD = 0.92


FEED_HINT_PATH_SEGMENTS = ("/feed", "/feeds", "/rss", "/atom", "/sitemap")
_OUTBOUND_LINK_ANCHOR_FALLBACK_SQL = (
    'INSERT INTO "outbound_links" '
    '("target_url","is_internal","discovered_at","source_page_id") '
    'VALUES ($1,$2,$3,$4) '
    'ON CONFLICT ("source_page_id","target_url") DO NOTHING'
)

HTML_KIND = "html"
SITEMAP_XML_KIND = "sitemap_xml"
FEED_XML_KIND = "feed_xml"
XML_CONTENT_TYPES = {"application/xml", "text/xml", "application/rss+xml", "application/atom+xml"}
SITEMAP_TASK_KINDS = {TASK_KIND_SITEMAP_INDEX, TASK_KIND_SITEMAP_URLSET}
XML_HEAD_SCAN_LENGTH = 2048
DOMAIN_BUCKETS = (
    ("0-9", tuple("0123456789")),
    ("a-f", tuple("abcdef")),
    ("g-l", tuple("ghijkl")),
    ("m-r", tuple("mnopqr")),
    ("s-z", tuple("stuvwxyz")),
)

_content_length_sum: dict[tuple[str, str], int] = defaultdict(int)
_content_length_count: dict[tuple[str, str], int] = defaultdict(int)


def _has_feed_hint(url: str) -> bool:
    parsed = urlparse(url)
    path = (parsed.path or "").lower()
    query = (parsed.query or "").lower()
    return any(segment in path for segment in FEED_HINT_PATH_SEGMENTS) or "feed=" in query


def _source_label(source_id: Optional[int]) -> str:
    if source_id is None:
        return "unknown"
    return f"source_{source_id}"


def _domain_bucket(domain: str) -> str:
    domain = (domain or "").lower()
    if not domain:
        return "unknown"

    first_char = domain[0]
    for bucket, chars in DOMAIN_BUCKETS:
        if first_char in chars:
            return bucket
    return "other"


@dataclass(frozen=True)
class FetchResult:
    status_code: Optional[int]
    content: Optional[str]
    skipped: bool
    document_kind: str = HTML_KIND
    content_type: str = ""
    is_feed_detected_by_content: bool = False
    skip_reason: Optional[str] = None
    latency_seconds: float = 0.0
    error: Optional[Exception] = None


def get_process_pool():
    global _PROCESS_POOL
    global _PROCESS_POOL_SHUTDOWN
    if _PROCESS_POOL is None:
        _PROCESS_POOL = ProcessPoolExecutor(
            max_workers=min(4, os.cpu_count() or 1)
        )
        _PROCESS_POOL_SHUTDOWN = False
    return _PROCESS_POOL


def shutdown_process_pool() -> None:
    """Shut down shared inference executors exactly once."""
    global _PROCESS_POOL
    global _PROCESS_POOL_SHUTDOWN

    pool = _PROCESS_POOL
    if pool is None:
        _PROCESS_POOL_SHUTDOWN = True
        return

    if _PROCESS_POOL_SHUTDOWN:
        return

    pool.shutdown(wait=True, cancel_futures=True)

    _PROCESS_POOL_SHUTDOWN = True
    _PROCESS_POOL = None

    global _GPU_INFERENCE_POOL
    global _GPU_INFERENCE_POOL_SHUTDOWN

    gpu_pool = _GPU_INFERENCE_POOL
    if gpu_pool is not None and not _GPU_INFERENCE_POOL_SHUTDOWN:
        gpu_pool.shutdown(wait=True, cancel_futures=True)

    _GPU_INFERENCE_POOL_SHUTDOWN = True
    _GPU_INFERENCE_POOL = None


def get_gpu_inference_pool(max_workers: int) -> ThreadPoolExecutor:
    global _GPU_INFERENCE_POOL
    global _GPU_INFERENCE_POOL_SHUTDOWN
    if _GPU_INFERENCE_POOL is None:
        _GPU_INFERENCE_POOL = ThreadPoolExecutor(max_workers=max(1, max_workers))
        _GPU_INFERENCE_POOL_SHUTDOWN = False
    return _GPU_INFERENCE_POOL


def get_gpu_inference_semaphore(max_concurrency: int) -> asyncio.Semaphore:
    global _GPU_INFERENCE_SEMAPHORE
    if _GPU_INFERENCE_SEMAPHORE is None:
        _GPU_INFERENCE_SEMAPHORE = asyncio.Semaphore(max(1, max_concurrency))
    return _GPU_INFERENCE_SEMAPHORE



class Worker:
    def __init__(self, queue: RadarQueueManager, mongo: MongoStorageManager, worker_id: int):
        self.queue = queue
        self.mongo = mongo
        self.worker_id = worker_id
        self.name = f"Worker-{worker_id}"
        config = load_config()
        self.user_agent = config.crawler_user_agent
        self.client: Optional[httpx.AsyncClient] = None
        self.robots_handler: Optional[RobotsHandler] = None
        self.request_timeout = config.request_timeout
        self.inference_mode = (config.inference_mode or "cpu").strip().lower()
        self.inference_max_concurrency = max(1, config.inference_max_concurrency or 1)
        self.language_purity_min_confidence = max(0.0, min(1.0, float(config.language_purity_min_confidence or 0.35)))
        self.language_policy_mode = (config.language_policy_mode or "downgrade").strip().lower()
        self.near_dup_threshold = max(0.0, min(1.0, float(config.near_dup_threshold or DEFAULT_NEAR_DUP_THRESHOLD)))
        self.lag_soft_limit = int(config.lag_soft_limit)
        self.lag_hard_limit = int(config.lag_hard_limit)
        self.lag_failsafe_limit = int(config.lag_failsafe_limit)
        self.bp_soft_sleep = float(config.backpressure_soft_sleep_seconds)
        self.bp_hard_sleep = float(config.backpressure_hard_sleep_seconds)
        self.bp_failsafe_sleep = float(config.backpressure_failsafe_sleep_seconds)
        self.latency_window: deque[float] = deque(maxlen=LATENCY_WINDOW_SIZE)
        self.target_concurrency = 1.0
        self.rate_limiter = DomainRateLimiter(
            config.rate_limit_url,
            default_delay_seconds=config.domain_rate_limit_default_delay_seconds,
            max_concurrency=config.domain_rate_limit_max_concurrency,
        )

        if config.cuda_visible_devices:
            os.environ["CUDA_VISIBLE_DEVICES"] = config.cuda_visible_devices

    @staticmethod
    def _percentile(values: list[float], percentile: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        rank = (len(ordered) - 1) * percentile
        lower = int(rank)
        upper = min(lower + 1, len(ordered) - 1)
        if upper == lower:
            return ordered[lower]
        weight = rank - lower
        return ordered[lower] * (1.0 - weight) + ordered[upper] * weight

    def _record_latency_and_adjust(self, latency_seconds: float) -> None:
        self.latency_window.append(max(0.0, float(latency_seconds)))
        if len(self.latency_window) < 10:
            return

        values = list(self.latency_window)
        p95 = self._percentile(values, 0.95)
        p99 = self._percentile(values, 0.99)

        worker_label = str(self.worker_id)
        LATENCY_P95.labels(worker=worker_label).set(p95)

        previous_target = self.target_concurrency
        if p95 >= LATENCY_P95_THRESHOLD_SECONDS:
            self.target_concurrency = max(
                CONCURRENCY_MIN_SCALE,
                self.target_concurrency - CONCURRENCY_STEP_DOWN,
            )
        elif p95 <= LATENCY_RECOVERY_THRESHOLD_SECONDS:
            self.target_concurrency = min(
                1.0,
                self.target_concurrency + CONCURRENCY_STEP_UP,
            )
        TARGET_CONCURRENCY.labels(worker=worker_label).set(self.target_concurrency)

        if previous_target != self.target_concurrency:
            logger.info(
                f"[{self.name}] Adaptive throttle adjusted target_concurrency "
                f"{previous_target:.2f} -> {self.target_concurrency:.2f} "
                f"(p95={p95:.3f}s, p99={p99:.3f}s, window={len(values)})."
            )

    async def _extract_page(
        self,
        html_content: str,
        url: str,
        domain_profile=None,
        domain_context: Optional[ParserDomainContext] = None,
    ) -> ExtractionResult:
        loop = asyncio.get_running_loop()
        process_page_params = inspect.signature(process_page_sync).parameters
        process_page_args = [html_content, url, False]

        if "domain_profile" in process_page_params:
            process_page_args.append(domain_profile)

        if "domain_context" in process_page_params:
            process_page_args.append(domain_context)

        if self.inference_mode == "gpu":
            semaphore = get_gpu_inference_semaphore(self.inference_max_concurrency)
            async with semaphore:
                return await loop.run_in_executor(
                    get_gpu_inference_pool(self.inference_max_concurrency),
                    process_page_sync,
                    *process_page_args,
                )

        return await loop.run_in_executor(
            get_process_pool(),
            process_page_sync,
            *process_page_args,
        )

    async def _load_parser_domain_context(self, domain: str) -> ParserDomainContext:
        if not domain:
            return ParserDomainContext(frequent_fingerprints=frozenset())

        frequent_fingerprints: set[str] = set()
        if self.mongo and hasattr(self.mongo, "metadata_collection") and self.mongo.metadata_collection is not None:
            doc = await self.mongo.metadata_collection.find_one(
                {"kind": "domain_block_fingerprint", "domain": domain},
                {"recent_pages": 1},
            )
            if doc:
                counter: dict[str, int] = {}
                for page in doc.get("recent_pages", []):
                    for fp in page.get("fingerprints", []):
                        counter[fp] = counter.get(fp, 0) + 1
                frequent_fingerprints = {
                    fp for fp, cnt in counter.items() if cnt >= max(DOMAIN_FP_REPEAT_THRESHOLD, 2)
                }

        return ParserDomainContext(
            frequent_fingerprints=frozenset(frequent_fingerprints),
            min_text_length=DOMAIN_FP_MIN_TEXT_LENGTH,
            repeat_threshold=DOMAIN_FP_REPEAT_THRESHOLD,
        )


    async def _apply_backpressure(self) -> None:
        if self.target_concurrency < 1.0:
            adaptive_delay = self.bp_soft_sleep * (1.0 / self.target_concurrency - 1.0)
            if adaptive_delay > 0:
                await asyncio.sleep(adaptive_delay)

        lag = await self.queue.count_scheduled()
        if lag >= self.lag_failsafe_limit:
            BACKPRESSURE_LEVEL.set(3)
            await asyncio.sleep(self.bp_failsafe_sleep)
            return
        if lag >= self.lag_hard_limit:
            BACKPRESSURE_LEVEL.set(2)
            await asyncio.sleep(self.bp_hard_sleep)
            return
        if lag >= self.lag_soft_limit:
            BACKPRESSURE_LEVEL.set(1)
            await asyncio.sleep(self.bp_soft_sleep)
            return
        BACKPRESSURE_LEVEL.set(0)

    async def run(self):
        logger.info(f"{self.name} started.")
        worker_label = str(self.worker_id)
        TARGET_CONCURRENCY.labels(worker=worker_label).set(self.target_concurrency)
        LATENCY_P95.labels(worker=worker_label).set(0.0)
        async with httpx.AsyncClient(timeout=self.request_timeout, follow_redirects=True) as client:
            self.client = client
            self.robots_handler = RobotsHandler(client, self.user_agent, rate_limiter=self.rate_limiter)

            while True:
                try:
                    await self._apply_backpressure()
                except Exception:
                    logger.exception(f"[{self.name}] Backpressure controller failed; continuing without throttle for this cycle.")
                try:
                    task = await self.queue.dequeue_task()
                except Exception:
                    logger.exception(f"[{self.name}] Failed to dequeue task; worker will retry.")
                    await asyncio.sleep(1)
                    continue

                if not task:
                    await asyncio.sleep(1)
                    continue

                logger.bind(
                    event="task_dequeued",
                    worker=self.name,
                    task_id=task.id,
                    url=task.url,
                    source_id=task.source_id,
                    correlation_id=task.correlation_id,
                ).info("Task dequeued")

                try:
                    await self.process_url(task)
                except Exception as exc:
                    logger.error(f"[{self.name}] Unhandled error for {task.url}: {exc}")
                    retry_state = await self.queue.reschedule(
                        task.id,
                        delay_seconds=30,
                        base_delay_seconds=30,
                        max_failures=3,
                        error_code="CRITICAL_FAIL",
                        error_category="UNEXPECTED",
                    )
                    if retry_state is None:
                        await self.queue.mark_terminal_failed(
                            task.id,
                            error_code="CRITICAL_FAIL",
                            error_category="UNEXPECTED",
                        )
                    logger.error(
                        f"[{self.name}] critical failure for {task.url}; "
                        f"last_error_code=CRITICAL_FAIL error_category=UNEXPECTED "
                        f"fail_count={retry_state['fail_count'] if retry_state else 'terminal'} "
                        f"next_retry_at={retry_state['scheduled_for'] if retry_state else None}"
                    )

    async def _create_crawl_error_log_safe(
        self,
        *,
        url: str,
        status_code: Optional[int],
        error_message: str,
    ) -> None:
        try:
            await CrawlErrorLog.create(url=url, error_message=error_message, status_code=status_code)
        except Exception:
            logger.exception(
                f"[{self.name}] Failed to persist CrawlErrorLog for {url}; continuing without blocking worker."
            )

    async def _upsert_crawled_page(
        self,
        *,
        conn,
        url: str,
        status_code: int,
        title: str,
        content_preview: str,
    ) -> CrawledPage:
        for attempt in range(2):
            try:
                page, _ = await CrawledPage.update_or_create(
                    url=url,
                    defaults={
                        "status_code": status_code,
                        "title": title[:500],
                        "content_preview": content_preview[:1000],
                    },
                    using_db=conn,
                )
                return page
            except IntegrityError:
                if attempt == 0:
                    logger.warning(
                        f"[{self.name}] IntegrityError while saving {url}; retrying upsert to recover from race condition."
                    )
                    continue
                raise

        raise RuntimeError("Failed to upsert crawled page after retries")

    async def _fetch(self, url: str) -> FetchResult:
        worker_label = str(self.worker_id)
        start_time = time.perf_counter()

        try:
            resp = await self.client.get(
                url,
                headers={"User-Agent": self.user_agent, "Accept-Language": "fa-IR,fa;q=0.9"},
            )
        except httpx.RequestError as exc:
            latency = time.perf_counter() - start_time
            self._record_latency_and_adjust(latency)
            return FetchResult(
                status_code=0,
                content=None,
                skipped=False,
                latency_seconds=latency,
                error=exc,
            )

        latency = time.perf_counter() - start_time
        REQUEST_LATENCY.labels(worker=worker_label).observe(latency)
        self._record_latency_and_adjust(latency)

        if resp.status_code != 200:
            return FetchResult(status_code=resp.status_code, content=None, skipped=False, latency_seconds=latency)

        content_type = resp.headers.get("Content-Type", "").lower()
        document_kind = self._detect_document_kind(content_type, url=url)

        if document_kind in {SITEMAP_XML_KIND, FEED_XML_KIND}:
            XML_DOCUMENT_DISCOVERED.labels(worker=worker_label, document_kind=document_kind).inc()

        content_length_header = resp.headers.get("Content-Length")
        if content_length_header:
            try:
                if int(content_length_header) > MAX_DOWNLOAD_BYTES:
                    SKIPPED_LARGE_BODIES.labels(worker=worker_label).inc()
                    return FetchResult(
                        status_code=resp.status_code,
                        content=None,
                        skipped=True,
                        document_kind=document_kind,
                        content_type=content_type,
                        skip_reason="body_too_large",
                        latency_seconds=latency,
                    )
            except ValueError:
                logger.debug(f"[{self.name}] Invalid content-length for {url}: {content_length_header}")

        raw_body = resp.content
        if len(raw_body) > MAX_DOWNLOAD_BYTES:
            SKIPPED_LARGE_BODIES.labels(worker=worker_label).inc()
            return FetchResult(
                status_code=resp.status_code,
                content=None,
                skipped=True,
                document_kind=document_kind,
                content_type=content_type,
                skip_reason="body_too_large",
                latency_seconds=latency,
            )

        html_content = resp.text
        if document_kind is None:
            document_kind = self._detect_document_kind_from_content(html_content, url=url)
            if document_kind is None:
                SKIPPED_NON_HTML.labels(worker=worker_label).inc()
                return FetchResult(
                    status_code=resp.status_code,
                    content=None,
                    skipped=True,
                    content_type=content_type,
                    skip_reason="unsupported_content",
                    latency_seconds=latency,
                )

        if document_kind == HTML_KIND:
            sniffed_kind = self._detect_document_kind_from_content(html_content, url=url)
            if sniffed_kind in {SITEMAP_XML_KIND, FEED_XML_KIND}:
                document_kind = sniffed_kind

        is_feed_detected_by_content = looks_like_feed(html_content, content_type=content_type)
        if not html_content:
            return FetchResult(
                status_code=resp.status_code,
                content=None,
                skipped=False,
                document_kind=document_kind,
                content_type=content_type,
                is_feed_detected_by_content=is_feed_detected_by_content,
                latency_seconds=latency,
            )

        return FetchResult(
            status_code=resp.status_code,
            content=html_content,
            skipped=False,
            document_kind=document_kind,
            content_type=content_type,
            is_feed_detected_by_content=is_feed_detected_by_content,
            latency_seconds=latency,
        )

    def _detect_document_kind(self, content_type: str, *, url: str = "") -> Optional[str]:
        normalized = content_type.split(";", 1)[0].strip().lower()
        if "text/html" in content_type:
            return HTML_KIND
        if normalized in XML_CONTENT_TYPES:
            if normalized in {"application/rss+xml", "application/atom+xml"}:
                return FEED_XML_KIND
            if "sitemap" in (url or "").lower():
                return SITEMAP_XML_KIND
            return SITEMAP_XML_KIND
        return None

    def _detect_document_kind_from_content(self, content: str, *, url: str = "") -> Optional[str]:
        head = (content or "")[:XML_HEAD_SCAN_LENGTH].lstrip().lower()
        if not head:
            return None

        has_xml_shape = (
            head.startswith("<?xml")
            or head.startswith("<urlset")
            or head.startswith("<sitemapindex")
            or head.startswith("<rss")
            or head.startswith("<feed")
            or head.startswith("<rdf")
        )
        if not has_xml_shape:
            return None

        if any(tag in head for tag in ("<rss", "<feed", "<rdf", "<channel", "<item")):
            return FEED_XML_KIND

        if "<sitemapindex" in head or "<urlset" in head:
            return SITEMAP_XML_KIND

        if "sitemap" in (url or "").lower():
            return SITEMAP_XML_KIND

        return SITEMAP_XML_KIND

    @staticmethod
    def _detect_sitemap_task_kind_from_content(content: str) -> str:
        lowered = content.lower()
        if "<sitemapindex" in lowered:
            return TASK_KIND_SITEMAP_INDEX
        return TASK_KIND_SITEMAP_URLSET


    async def _link_production_paused(self) -> bool:
        try:
            return bool(await self.queue.should_pause_link_production())
        except AttributeError:
            return False
        except Exception:
            logger.exception(f"[{self.name}] Link-production backpressure check failed; allowing enqueue.")
            return False

    async def _process_sitemap_xml(self, task: FrontierTask, fetch_result: FetchResult) -> bool:
        content = fetch_result.content
        if not content:
            return False

        worker_label = str(self.worker_id)
        xml_result = parse_xml_document(content, fetch_result.document_kind)
        if not xml_result.text:
            return False

        detected_kind = self._detect_sitemap_task_kind_from_content(content)
        await self.mongo.save_page(task.url, fetch_result.status_code, content)
        await self.mongo.save_parsed_text(
            task.url,
            xml_result.text,
            {
                "document_kind": xml_result.document_kind,
                "xml_discovered_count": len(xml_result.discovered_urls),
                "task_kind": detected_kind,
            },
            metadata={
                "document_kind": xml_result.document_kind,
                "xml_title": xml_result.title,
                "task_kind": detected_kind,
            },
        )

        if await self._link_production_paused():
            logger.info(f"[{self.name}] Paused sitemap link production until queue completion ratio recovers")
        elif detected_kind == TASK_KIND_SITEMAP_INDEX:
            for link_url in xml_result.discovered_urls[:200]:
                await self.queue.enqueue_url(
                    link_url,
                    source_id=task.source_id,
                    depth=task.depth,
                    task_kind=TASK_KIND_SITEMAP_INDEX,
                )
        else:
            for link_url in xml_result.discovered_urls[:500]:
                await self.queue.enqueue_url(
                    link_url,
                    source_id=task.source_id,
                    depth=task.depth,
                    task_kind=TASK_KIND_PAGE,
                )

        XML_DOCUMENT_PROCESSED.labels(
            worker=worker_label,
            document_kind=fetch_result.document_kind,
        ).inc()
        return True

    async def _load_domain_policy(self, url: str) -> Optional[DomainCrawlPolicy]:
        domain = get_domain(url)
        if not domain:
            return None

        try:
            policy, _ = await DomainCrawlPolicy.get_or_create(domain=domain)
            return policy
        except ConfigurationError:
            logger.debug(f"[{self.name}] DomainCrawlPolicy storage not initialized; skipping domain policy checks")
            return None

    async def _wait_or_reschedule_for_domain_policy(self, task: FrontierTask, policy: Optional[DomainCrawlPolicy]) -> bool:
        if not policy or not policy.next_allowed_at:
            return False

        now = datetime.now(timezone.utc)
        next_allowed = policy.next_allowed_at
        if next_allowed.tzinfo is None:
            next_allowed = next_allowed.replace(tzinfo=timezone.utc)

        if next_allowed <= now:
            return False

        delay_seconds = max(1, int((next_allowed - now).total_seconds() + 0.999))
        if hasattr(self.queue, "reschedule"):
            rescheduled = await self.queue.reschedule(
                task.id,
                delay_seconds=delay_seconds,
                base_delay_seconds=delay_seconds,
                error_code="DOMAIN_DELAY",
                error_category="NETWORK",
            )
            if rescheduled:
                CRAWLER_RATE_LIMIT_HITS.labels(worker=str(self.worker_id), reason="domain_policy_delay").inc()
                CRAWLER_DOMAIN_DELAY_SECONDS.labels(worker=str(self.worker_id), reason="domain_policy_delay").observe(delay_seconds)
                logger.info(f"[{self.name}] Rescheduled {task.url} for domain delay ({delay_seconds}s)")
                return True

        logger.info(f"[{self.name}] Sleeping {delay_seconds}s for domain delay on {task.url}")
        await asyncio.sleep(delay_seconds)
        return False

    async def _update_domain_policy_after_fetch(
        self,
        policy: Optional[DomainCrawlPolicy],
        fetch_result: Optional[FetchResult],
    ) -> None:
        if not policy or not fetch_result:
            return

        status_code = fetch_result.status_code
        has_countable_response = bool(status_code and status_code > 0 and fetch_result.error is None)
        if not has_countable_response:
            return

        now = datetime.now(timezone.utc)
        async with in_transaction() as conn:
            updated_policy = await register_successful_fetch(
                conn,
                domain=policy.domain,
                min_delay_ms=policy.min_delay_ms,
                daily_limit=policy.daily_limit,
                now=now,
            )

        policy.last_crawled_at = updated_policy["last_crawled_at"]
        policy.next_allowed_at = updated_policy["next_allowed_at"]
        policy.crawled_today = updated_policy["crawled_today"]
        policy.counter_date = updated_policy["counter_date"]

    async def _persist_outbound_links(self, conn, outbound_link_rows: list[OutboundLink]) -> None:
        if not outbound_link_rows:
            return

        try:
            await OutboundLink.bulk_create(
                outbound_link_rows,
                ignore_conflicts=True,
                using_db=conn,
            )
            return
        except OperationalError as exc:
            if not self._is_missing_anchor_text_column_error(exc):
                raise

        logger.warning(
            f"[{self.name}] outbound_links.anchor_text column is missing; "
            "falling back to insert without anchor text"
        )
        await self._persist_outbound_links_without_anchor_text(conn, outbound_link_rows)

    @staticmethod
    def _is_missing_anchor_text_column_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return (
            'column "anchor_text"' in message
            and 'outbound_links' in message
            and 'does not exist' in message
        )

    async def _persist_outbound_links_without_anchor_text(self, conn, outbound_link_rows: list[OutboundLink]) -> None:
        now = datetime.now(timezone.utc)
        values = [
            [
                row.target_url,
                row.is_internal,
                now,
                row.source_page_id,
            ]
            for row in outbound_link_rows
        ]
        await conn.execute_many(_OUTBOUND_LINK_ANCHOR_FALLBACK_SQL, values)

    async def _find_exact_duplicate_page_id(self, *, hash_text: str, domain: str, source_id: Optional[int], current_url: str):
        try:
            query = PageMetadata.filter(hash_text=hash_text, page_domain=domain).exclude(page__url=current_url)
            if source_id is not None:
                query = query.filter(source_id=source_id)
            query = query.order_by("id").limit(DUPLICATE_RECENT_WINDOW).prefetch_related("page")
            matches = await query
        except (ConfigurationError, OperationalError):
            return None

        if not matches:
            return None

        for match in matches:
            if not match.is_exact_duplicate and not match.duplicate_of_page_id and not match.skip_indexing:
                return match.page_id
        return matches[0].page_id

    async def _find_near_duplicate(self, *, fingerprint: int, domain: str, source_id: Optional[int], current_url: str):
        try:
            query = PageMetadata.filter(page_domain=domain, near_dup_fingerprint__isnull=False).exclude(page__url=current_url)
            if source_id is not None:
                query = query.filter(source_id=source_id)
            query = query.order_by("-id").limit(NEAR_DUP_RECENT_WINDOW)
            candidates = await query
        except (ConfigurationError, OperationalError):
            return None

        best_match = None
        for candidate in candidates:
            if not candidate.near_dup_fingerprint:
                continue
            try:
                candidate_fp = int(candidate.near_dup_fingerprint, 16)
            except ValueError:
                continue

            score = simhash_similarity(fingerprint, candidate_fp)
            if score >= self.near_dup_threshold and (best_match is None or score > best_match[1]):
                best_match = (candidate.page_id, score)

        return best_match

    async def process_url(self, task: FrontierTask):
        url = task.url
        worker_label = str(self.worker_id)

        try:
            # 1. Robots & Policy Check
            robots_result = await self.robots_handler.is_allowed(url)
            if isinstance(robots_result, bool):
                robots_result = type("_LegacyRobotsResult", (), {
                    "allowed": robots_result,
                    "reason": RobotsReason.ALLOW_RULE.value if robots_result else RobotsReason.DISALLOW_RULE.value,
                    "source": "LEGACY",
                    "error": None,
                })()
            domain = get_domain(url)
            robots_fail_mode = getattr(self.robots_handler, "fail_mode", RobotsFailMode.DENY)
            robots_fail_mode_value = getattr(robots_fail_mode, "value", str(robots_fail_mode))

            logger.info(
                "[{}] robots check domain={} mode={} allowed={} reason={} source={}",
                self.name,
                domain,
                robots_fail_mode_value,
                robots_result.allowed,
                robots_result.reason,
                robots_result.source,
            )

            if not robots_result.allowed:
                ROBOTS_SKIPPED.labels(worker=worker_label).inc()
                if robots_result.reason in {RobotsReason.FETCH_ERROR.value, RobotsReason.PARSE_ERROR.value}:
                    ROBOTS_FAIL_CLOSED.labels(mode=robots_fail_mode_value).inc()
                logger.info(f"[{self.name}] Blocked by robots policy: {url}; reason={robots_result.reason}")
                await self.queue.mark_done(task.id, None)
                return

            if (
                robots_result.reason in {RobotsReason.FETCH_ERROR.value, RobotsReason.PARSE_ERROR.value}
                and robots_fail_mode == RobotsFailMode.ALLOW
            ):
                ROBOTS_FAIL_OPEN.labels(mode=robots_fail_mode_value).inc()
                logger.warning(
                    "[{}] robots fail-open audit domain={} mode={} url={} reason={} error={}",
                    self.name,
                    domain,
                    robots_fail_mode_value,
                    url,
                    robots_result.reason,
                    robots_result.error,
                )

            domain_policy = await self._load_domain_policy(url)
            if await self._wait_or_reschedule_for_domain_policy(task, domain_policy):
                return

            # 2. Network Fetch
            rate_decision = await self.rate_limiter.acquire(url)
            if not rate_decision.allowed:
                delay_seconds = max(1, int(rate_decision.delay_seconds + 0.999))
                CRAWLER_RATE_LIMIT_HITS.labels(worker=worker_label, reason=rate_decision.reason).inc()
                CRAWLER_DOMAIN_DELAY_SECONDS.labels(worker=worker_label, reason=rate_decision.reason).observe(delay_seconds)
                retry_state = await self.queue.reschedule(
                    task.id,
                    delay_seconds=delay_seconds,
                    base_delay_seconds=delay_seconds,
                    max_failures=1000,
                    error_code="DOMAIN_RATE_LIMIT",
                    error_category="NETWORK",
                )
                logger.info(f"[{self.name}] Rescheduled {url} for centralized domain rate limit ({rate_decision.delay_seconds:.1f}s)")
                if retry_state is None:
                    await asyncio.sleep(rate_decision.delay_seconds)
                return

            fetch_result = None
            try:
                fetch_result = await self._fetch(url)
                health_decision = await self.rate_limiter.register_response(url, fetch_result.status_code, fetch_result.latency_seconds)
                if health_decision.paused:
                    CRAWLER_RATE_LIMIT_HITS.labels(worker=worker_label, reason=health_decision.reason).inc()
                    CRAWLER_DOMAIN_DELAY_SECONDS.labels(worker=worker_label, reason=health_decision.reason).observe(health_decision.delay_seconds)
            finally:
                await self.rate_limiter.release(url, rate_decision.token)

            await self._update_domain_policy_after_fetch(domain_policy, fetch_result)
            if fetch_result.error:
                await self._handle_error(task, fetch_result.error, fetch_result.status_code or 0)
                return

            if fetch_result.status_code != 200:
                await self.queue.mark_done(task.id, fetch_result.status_code)
                return

            if fetch_result.skipped:
                logger.info(f"[{self.name}] Skipping {url}; reason={fetch_result.skip_reason}")
                await self.queue.mark_done(task.id, fetch_result.status_code)
                return

            content = fetch_result.content
            if not content:
                await self.queue.mark_done(task.id, fetch_result.status_code)
                return

            if task.task_kind in SITEMAP_TASK_KINDS:
                handled = await self._process_sitemap_xml(task, fetch_result)
                if handled:
                    await self.queue.mark_done(task.id, fetch_result.status_code)
                    return

            feed_hint_by_url = _has_feed_hint(url)
            is_feed_detected_by_content = fetch_result.is_feed_detected_by_content
            document_kind = fetch_result.document_kind
            if not feed_hint_by_url and is_feed_detected_by_content and document_kind == HTML_KIND:
                document_kind = FEED_XML_KIND

            if document_kind in {SITEMAP_XML_KIND, FEED_XML_KIND}:
                xml_result = parse_xml_document(content, document_kind)
                is_valid_xml_body = bool(xml_result.text)

                if is_valid_xml_body:
                    await self.mongo.save_page(url, fetch_result.status_code, content)
                    await self.mongo.save_parsed_text(
                        url,
                        xml_result.text,
                        {
                            "document_kind": xml_result.document_kind,
                            "xml_discovered_count": len(xml_result.discovered_urls),
                            "feed_hint_by_url": feed_hint_by_url,
                            "is_feed_detected_by_content": is_feed_detected_by_content,
                        },
                        metadata={
                            "document_kind": xml_result.document_kind,
                            "xml_title": xml_result.title,
                        },
                    )

                    sitemap_kind = self._detect_sitemap_task_kind_from_content(content)
                    if await self._link_production_paused():
                        logger.info(f"[{self.name}] Paused XML link production until queue completion ratio recovers")
                    elif sitemap_kind == TASK_KIND_SITEMAP_INDEX:
                        for link_url in xml_result.discovered_urls[:200]:
                            await self.queue.enqueue_url(
                                link_url,
                                source_id=task.source_id,
                                depth=task.depth,
                                task_kind=TASK_KIND_SITEMAP_INDEX,
                            )
                    else:
                        for link_url in xml_result.discovered_urls[:500]:
                            await self.queue.enqueue_url(
                                link_url,
                                source_id=task.source_id,
                                depth=task.depth,
                                task_kind=TASK_KIND_PAGE,
                            )

                    XML_DOCUMENT_PROCESSED.labels(
                        worker=worker_label,
                        document_kind=document_kind,
                    ).inc()
                    await self.queue.mark_done(task.id, fetch_result.status_code)
                    return

                if feed_hint_by_url:
                    await self._create_crawl_error_log_safe(
                        url=url,
                        status_code=fetch_result.status_code,
                        error_message="Feed/sitemap URL hint matched but XML body is structurally invalid; fallback to HTML parsing.",
                    )
                    logger.warning(
                        f"[{self.name}] Invalid XML for hinted feed URL; fallback to HTML parser: {url}"
                    )

            html_content = content

            # 3. CPU INTENSIVE TASK: Parsing via Executor
            # This is the Key Fix: Moving blocking soup logic off the event loop
            domain = get_domain(url)
            domain_profile = get_domain_prune_profile(domain)
            parser_domain_context = await self._load_parser_domain_context(domain)
            extract_result: ExtractionResult = await self._extract_page(
                html_content,
                url,
                domain_profile=domain_profile,
                domain_context=parser_domain_context,
            )

            if self.mongo and domain and extract_result.block_fingerprints:
                await self.mongo.update_domain_block_fingerprints(
                    domain=domain,
                    page_url=url,
                    fingerprint_counts=extract_result.block_fingerprints,
                    recent_window=DOMAIN_FP_RECENT_WINDOW,
                    repeat_threshold=DOMAIN_FP_REPEAT_THRESHOLD,
                    min_text_length=DOMAIN_FP_MIN_TEXT_LENGTH,
                )

            # 4. CPU INTENSIVE TASK: Quality Evaluation
            # Since evaluate_content_quality is now pure logic (no soup), we can run it here
            # or also in executor. Since it's fast on extracted text, running here is fine,
            # but for safety let's assume it's fast enough.
            quality_metrics = build_quality_features(
                result=extract_result,
                url=url
            )
            EXTRACTION_TEXT_HTML_RATIO.labels(worker=worker_label).observe(
                float(quality_metrics.get("text_html_ratio", 0.0) or 0.0)
            )
            EXTRACTION_SENTENCE_DROP_RATE.labels(worker=worker_label).observe(
                float(quality_metrics.get("sentence_drop_rate", 0.0) or 0.0)
            )

            if extract_result.ml_block_attempted:
                EXTRACTION_ML_ATTEMPTS.labels(worker=worker_label, component="block").inc()
                if extract_result.ml_block_fallback_used:
                    EXTRACTION_ML_FALLBACKS.labels(worker=worker_label, component="block").inc()

            if extract_result.ml_sentence_attempted:
                EXTRACTION_ML_ATTEMPTS.labels(worker=worker_label, component="sentence").inc()
                if extract_result.ml_sentence_fallback_used:
                    EXTRACTION_ML_FALLBACKS.labels(worker=worker_label, component="sentence").inc()

            page_kind = detect_page_kind(
                word_count=int(quality_metrics.get("word_count", 0) or 0),
                longest_block=int(quality_metrics.get("longest_block", 0) or 0),
                link_density=float(quality_metrics.get("link_density", 1.0) or 1.0),
                feed_hint=feed_hint_by_url,
                feed_content_detected=is_feed_detected_by_content,
                ul_count=int(quality_metrics.get("ul_count", 0) or 0),
                li_link_ratio=float(quality_metrics.get("li_link_ratio", 0.0) or 0.0),
            )
            quality_metrics["feed_hint_by_url"] = feed_hint_by_url
            quality_metrics["is_feed_detected_by_content"] = is_feed_detected_by_content
            quality_metrics["page_kind"] = page_kind

            canonical_hash = hash_canonical_text(extract_result.text)
            html_hash = hashlib.sha256(html_content.encode("utf-8")).hexdigest()
            near_dup_fp_value = simhash64(extract_result.text)
            near_dup_fp_hex = f"{near_dup_fp_value:016x}"

            exact_duplicate_of = await self._find_exact_duplicate_page_id(
                hash_text=canonical_hash,
                domain=domain,
                source_id=task.source_id,
                current_url=url,
            )
            if exact_duplicate_of:
                near_duplicate_of = None
                near_dup_score = None
            else:
                near_duplicate = await self._find_near_duplicate(
                    fingerprint=near_dup_fp_value,
                    domain=domain,
                    source_id=task.source_id,
                    current_url=url,
                )
                near_duplicate_of = near_duplicate[0] if near_duplicate else None
                near_dup_score = near_duplicate[1] if near_duplicate else None

            quality_metrics["hash_text"] = canonical_hash
            quality_metrics["hash_html"] = html_hash
            quality_metrics["is_exact_duplicate"] = bool(exact_duplicate_of)
            quality_metrics["is_near_duplicate"] = bool(near_duplicate_of)
            quality_metrics["near_dup_score"] = near_dup_score

            quality_metrics["language_purity_min_confidence"] = self.language_purity_min_confidence
            quality_metrics["language_policy_mode"] = self.language_policy_mode
            decision = make_page_decision(features=quality_metrics)
            if exact_duplicate_of or near_duplicate_of:
                decision["skip_indexing"] = True

            source_label = _source_label(task.source_id)
            domain_bucket = _domain_bucket(domain)
            metric_labels = {"source": source_label, "domain_bucket": domain_bucket}
            is_duplicate = bool(exact_duplicate_of or near_duplicate_of)
            is_useful_doc = (not is_duplicate) and (not bool(decision.get("skip_indexing")))
            text_length = int(extract_result.text_length or len(extract_result.text or ""))
            language_confidence = quality_metrics.get("language_confidence")
            if language_confidence is None:
                language_confidence = quality_metrics.get("persian_char_ratio", 0.0)
            language_confidence = max(0.0, min(1.0, float(language_confidence or 0.0)))

            PROCESSED_DOCS.labels(**metric_labels).inc()
            DUPLICATE_RATIO.labels(**metric_labels).set(1.0 if is_duplicate else 0.0)
            INDEXABILITY_RATIO.labels(**metric_labels).set(0.0 if decision.get("skip_indexing") else 1.0)

            if exact_duplicate_of:
                EXACT_DUPLICATES.labels(**metric_labels).inc()
            if near_duplicate_of:
                NEAR_DUPLICATES.labels(**metric_labels).inc()
            if is_duplicate:
                DUPLICATE_DOCS.labels(**metric_labels).inc()
            if is_useful_doc:
                UNIQUE_USEFUL_DOCS.labels(**metric_labels).inc()
                USEFUL_DOCS_PER_DAY.labels(**metric_labels).inc()

            content_key = (source_label, domain_bucket)
            _content_length_sum[content_key] += max(text_length, 0)
            _content_length_count[content_key] += 1
            AVG_CONTENT_LENGTH.labels(**metric_labels).set(
                _content_length_sum[content_key] / max(_content_length_count[content_key], 1)
            )
            LANGUAGE_CONFIDENCE.labels(**metric_labels).observe(language_confidence)

            parsed_text_payload = "" if exact_duplicate_of else extract_result.text

            # 5. Database Operations (Async)
            await self.mongo.save_page(url, fetch_result.status_code, html_content)
            await self.mongo.save_parsed_text(
                url,
                parsed_text_payload,
                quality_metrics,
                metadata={
                    "quality_confidence": quality_metrics.get("quality_confidence"),
                    "extraction_method": quality_metrics.get("extraction_method"),
                    "skip_indexing": decision.get("skip_indexing"),
                    "language_confidence": quality_metrics.get("language_confidence"),
                    "language_token_purity": quality_metrics.get("language_token_purity"),
                    "language_script_consistency": quality_metrics.get("language_script_consistency"),
                    "language_gate_triggered": decision.get("language_gate_triggered"),
                    "is_exact_duplicate": bool(exact_duplicate_of),
                    "is_near_duplicate": bool(near_duplicate_of),
                    "duplicate_of_page_id": exact_duplicate_of or near_duplicate_of,
                    "near_dup_score": near_dup_score,
                    "spam_score": decision.get("spam_score"),
                    "spam_flags": decision.get("spam_flags", []),
                    "spam_gate_triggered": decision.get("spam_gate_triggered", False),
                },
            )

            async with in_transaction() as conn:
                # Page Model
                page = await self._upsert_crawled_page(
                    conn=conn,
                    url=url,
                    status_code=fetch_result.status_code,
                    title=extract_result.title,
                    content_preview=extract_result.text,
                )

                # Metadata core (small hot-path row) and analytics (wide/high-churn row).
                is_exact_dup = bool(exact_duplicate_of)
                is_near_dup = bool(near_duplicate_of) and not is_exact_dup

                metadata, _ = await PageMetadata.update_or_create(
                    page=page,
                    defaults={
                        "canonical_url": extract_result.canonical,
                        "extractor_version": quality_metrics.get("extractor_version"),
                        "hash_text": canonical_hash,
                        "hash_html": html_hash,
                        "near_dup_fingerprint": near_dup_fp_hex,
                        "page_domain": domain,
                        "source_id": task.source_id,
                        "skip_indexing": decision.get("skip_indexing"),
                        "is_exact_duplicate": is_exact_dup,
                        "is_near_duplicate": is_near_dup,
                        "duplicate_of_page_id": exact_duplicate_of if is_exact_dup else near_duplicate_of,
                        "is_feed": decision.get("page_kind") == PageKind.FEED,
                        "is_feed_or_category": decision.get("is_feed_or_category", False),
                        "is_feed_hint_by_url": feed_hint_by_url,
                        "is_feed_detected_by_content": is_feed_detected_by_content,
                        "document_kind_detected": document_kind,
                    },
                    using_db=conn,
                )

                await PageMetadataAnalytics.update_or_create(
                    metadata=metadata,
                    defaults={
                        "html_length": extract_result.html_length,
                        "text_length": extract_result.text_length,
                        "link_count": len(extract_result.links),
                        "word_count": quality_metrics.get("word_count"),
                        "longest_block": quality_metrics.get("longest_block"),
                        "link_density": quality_metrics.get("link_density"),
                        "short_word_ratio": quality_metrics.get("short_word_ratio"),
                        "repetition_penalty": quality_metrics.get("repetition_penalty"),
                        "unique_word_ratio": quality_metrics.get("unique_word_ratio"),
                        "unique_word_ratio_norm": quality_metrics.get("unique_word_ratio_norm"),
                        "unique_word_ratio_raw": quality_metrics.get("unique_word_ratio_raw"),
                        "boilerplate_ratio": quality_metrics.get("boilerplate_ratio"),
                        "content_quality": decision.get("content_quality"),
                        "content_score": decision.get("content_score"),
                        "quality_confidence": quality_metrics.get("quality_confidence"),
                        "extraction_method": quality_metrics.get("extraction_method"),
                        "language_confidence": quality_metrics.get("language_confidence"),
                        "language_token_purity": quality_metrics.get("language_token_purity"),
                        "language_script_consistency": quality_metrics.get("language_script_consistency"),
                        "language_gate_triggered": decision.get("language_gate_triggered", False),
                        "near_dup_score": near_dup_score,
                        "spam_score": decision.get("spam_score"),
                        "spam_flags": decision.get("spam_flags", []),
                        "spam_gate_triggered": decision.get("spam_gate_triggered", False),
                    },
                    using_db=conn,
                )

                await PageDecision.update_or_create(
                    page=page,
                    decision_version=decision.get("decision_version", "decision:v2"),
                    defaults={
                        "content_quality": decision["content_quality"],
                        "content_score": decision["content_score"],
                        "skip_indexing": decision["skip_indexing"],
                    },
                    using_db=conn
                )

                # Links
                base_domain = get_domain(url)
                valid_links = []

                outbound_link_rows = []
                seen_links = set()


                for link_obj in extract_result.links:
                    if not is_valid_link(base_domain, link_obj.url):
                        continue

                    if link_obj.url in seen_links:
                        continue

                    seen_links.add(link_obj.url)
                    outbound_link_rows.append(
                        OutboundLink(
                            source_page=page,
                            target_url=link_obj.url,
                            is_internal=(get_domain(link_obj.url) == base_domain),
                            anchor_text=link_obj.anchor_text[:200],
                        )
                    )
                    valid_links.append(link_obj.url)
                if outbound_link_rows:
                    await self._persist_outbound_links(conn, outbound_link_rows)

            # 6. Enqueue new links
            if task.depth < (self.queue.max_depth or 3):
                if await self._link_production_paused():
                    logger.info(f"[{self.name}] Paused HTML link production until queue completion ratio recovers")
                else:
                    for link_url in valid_links[:100]:  # Limit per page
                        await self.queue.enqueue_url(link_url, source_id=task.source_id, depth=task.depth + 1, task_kind=TASK_KIND_PAGE)

            await self.queue.mark_done(task.id, 200)
            CRAWLED_PAGES.labels(worker=worker_label).inc()

        except Exception as e:
            logger.exception(f"Error processing {url}")
            await self._handle_error(task, e, 500)

    async def _handle_error(self, task, exc, status_code):
        error_msg = str(exc)[:500]
        error_code = "EXCEPTION"
        error_category = "UNEXPECTED"

        await self._create_crawl_error_log_safe(url=task.url, error_message=error_msg, status_code=status_code)

        try:
            retry_state = await self.queue.reschedule(
                task.id,
                delay_seconds=30,
                base_delay_seconds=30,
                max_failures=3,
                status_code=status_code,
                error_code=error_code,
                error_category=error_category,
            )
        except Exception:
            logger.exception(
                f"[{self.name}] Failed to reschedule {task.url}; attempting terminal mark to keep queue consistent."
            )
            retry_state = None

        if retry_state is None:
            try:
                await self.queue.mark_terminal_failed(
                    task.id,
                    status_code=status_code,
                    error_code=error_code,
                    error_category=error_category,
                )
            except Exception:
                logger.exception(
                    f"[{self.name}] Failed to mark terminal failure for {task.url}; continuing worker loop."
                )

        logger.warning(
            f"[{self.name}] error for {task.url}; "
            f"last_error_code={error_code} error_category={error_category} "
            f"fail_count={retry_state['fail_count'] if retry_state else 'terminal'} "
            f"next_retry_at={retry_state['scheduled_for'] if retry_state else None}"
        )

from contextlib import asynccontextmanager
from dataclasses import dataclass

import pytest
from tortoise.exceptions import OperationalError

import crawler.worker as worker_module
from crawler.parsing.html_extractor import ExtractedLink, ExtractionResult
from crawler.storage.radar_queue_manager import FrontierTask
from crawler.worker import FetchResult, Worker


@dataclass
class _DummyPage:
    url: str
    status_code: int | None = None
    title: str = ""
    content_preview: str = ""
    id: int = 1
    _saved_in_db: bool = True

class _DummyQueue:
    def __init__(self):
        self.max_depth = 1
        self.done_calls: list[tuple[int, int]] = []

    async def mark_done(self, task_id, status_code):
        self.done_calls.append((task_id, status_code))

    async def mark_failed(self, task_id, **kwargs):
        raise AssertionError(f"mark_failed should not be called: {task_id}, {kwargs}")

    async def reschedule(self, task_id, **kwargs):
        return {"scheduled_for": "later", "fail_count": 1}

    async def mark_terminal_failed(self, task_id, **kwargs):
        raise AssertionError(f"mark_terminal_failed should not be called: {task_id}, {kwargs}")

    async def enqueue_url(self, link_url, source_id, depth, task_kind="PAGE"):
        return None


class _DummyMongo:
    def __init__(self):
        self.saved_parsed_payloads = []

    async def save_page(self, *args, **kwargs):
        return None

    async def save_parsed_text(self, *args, **kwargs):
        self.saved_parsed_payloads.append({"args": args, "kwargs": kwargs})
        return None


class _DummyRobots:
    fail_mode = worker_module.RobotsFailMode.ALLOW

    async def is_allowed(self, url):
        return True


class _DummyLoop:
    def __init__(self, results):
        self._results = iter(results)

    async def run_in_executor(self, executor, func, *args):
        return next(self._results)


@pytest.mark.anyio
async def test_process_url_recrawl_updates_metadata_without_unique_violation(monkeypatch):
    queue = _DummyQueue()
    worker = Worker(queue=queue, mongo=_DummyMongo(), worker_id=7)
    worker.robots_handler = _DummyRobots()

    fetch_results = iter([
        FetchResult(status_code=200, content="<html><body>first</body></html>", skipped=False),
        FetchResult(status_code=200, content="<html><body>second</body></html>", skipped=False),
    ])

    async def _fake_fetch(url):
        return next(fetch_results)

    worker._fetch = _fake_fetch

    extraction_results = [
        ExtractionResult(
            title="A" * 510,
            text="X" * 1105,
            links=[],
            canonical="https://example.com/c1",
            html_length=100,
            text_length=11,
            meta_description="",
            link_density=0.1,
            list_stats=(0, 0.0),
        ),
        ExtractionResult(
            title="B" * 520,
            text="Y" * 1202,
            links=[],
            canonical="https://example.com/c2",
            html_length=120,
            text_length=17,
            meta_description="",
            link_density=0.2,
            list_stats=(0, 0.0),
        ),
    ]

    dummy_loop = _DummyLoop(extraction_results)
    monkeypatch.setattr(worker_module.asyncio, "get_running_loop", lambda: dummy_loop)
    monkeypatch.setattr(worker_module, "build_quality_features", lambda result, url: {
        "word_count": len(result.text.split()),
        "longest_block": 10,
        "link_density": result.link_density,
        "short_word_ratio": 0.2,
        "repetition_penalty": 0.1,
        "unique_word_ratio": 0.9,
        "quality_confidence": 0.87,
        "extraction_method": "ml_ensemble|sentence_ml",
    })
    monkeypatch.setattr(worker_module, "make_page_decision", lambda features: {
        "content_quality": "A",
        "content_score": 99,
        "skip_indexing": False,
    })

    @asynccontextmanager
    async def _fake_transaction():
        yield object()

    monkeypatch.setattr(worker_module, "in_transaction", _fake_transaction)

    pages: dict[str, _DummyPage] = {}

    page_defaults_history: list[dict] = []

    async def _fake_update_or_create(url, defaults, using_db):
        page_defaults_history.append(defaults)
        if url not in pages:
            pages[url] = _DummyPage(url=url, status_code=503, title="old", content_preview="old")
            created = True
        else:
            created = False

        for key, value in defaults.items():
            setattr(pages[url], key, value)

        return pages[url], created

    monkeypatch.setattr(worker_module.CrawledPage, "update_or_create", _fake_update_or_create)

    metadata_by_page: dict[str, dict] = {}
    analytics_by_page: dict[str, dict] = {}

    async def _fake_metadata_update_or_create(page, defaults, using_db):
        created = page.url not in metadata_by_page
        metadata_by_page[page.url] = defaults
        return metadata_by_page[page.url], created

    async def _fake_analytics_update_or_create(metadata, defaults, using_db):
        analytics_by_page["https://example.com/post"] = defaults
        return analytics_by_page["https://example.com/post"], True

    async def _unexpected_create(*args, **kwargs):
        raise AssertionError("PageMetadata.create must not be used in recrawl path")

    monkeypatch.setattr(worker_module.PageMetadata, "update_or_create", _fake_metadata_update_or_create)
    monkeypatch.setattr(worker_module.PageMetadataAnalytics, "update_or_create", _fake_analytics_update_or_create)
    monkeypatch.setattr(worker_module.PageMetadata, "create", _unexpected_create)
    async def _fake_page_decision_update_or_create(*args, **kwargs):
        return None, True

    async def _fake_outbound_link_create(*args, **kwargs):
        return None

    monkeypatch.setattr(worker_module.PageDecision, "update_or_create", _fake_page_decision_update_or_create)
    monkeypatch.setattr(worker_module.OutboundLink, "create", _fake_outbound_link_create)

    task1 = FrontierTask(id=1, url="https://example.com/post", source_id=0, depth=0, priority=1)
    task2 = FrontierTask(id=2, url="https://example.com/post", source_id=0, depth=0, priority=1)

    await worker.process_url(task1)
    await worker.process_url(task2)

    assert len(metadata_by_page) == 1
    assert metadata_by_page["https://example.com/post"]["canonical_url"] == "https://example.com/c2"
    assert analytics_by_page["https://example.com/post"]["html_length"] == 120
    assert analytics_by_page["https://example.com/post"]["quality_confidence"] == 0.87
    assert analytics_by_page["https://example.com/post"]["extraction_method"] == "ml_ensemble|sentence_ml"
    assert page_defaults_history[0]["status_code"] == 200
    assert len(page_defaults_history[0]["title"]) == 500
    assert len(page_defaults_history[0]["content_preview"]) == 1000
    assert page_defaults_history[1]["status_code"] == 200
    assert len(page_defaults_history[1]["title"]) == 500
    assert len(page_defaults_history[1]["content_preview"]) == 1000
    assert pages["https://example.com/post"].status_code == 200
    assert pages["https://example.com/post"].title == "B" * 500
    assert queue.done_calls == [(1, 200), (2, 200)]



@pytest.mark.anyio
async def test_process_url_persists_outbound_links_with_bulk_create(monkeypatch):
    queue = _DummyQueue()
    worker = Worker(queue=queue, mongo=_DummyMongo(), worker_id=8)
    worker.robots_handler = _DummyRobots()

    async def _fake_fetch(url):
        return FetchResult(status_code=200, content="<html><body>links</body></html>", skipped=False)

    worker._fetch = _fake_fetch

    extraction_result = ExtractionResult(
        title="Valid title",
        text="body text",
        links=[
            ExtractedLink(url="https://example.com/about", anchor_text="About"),
            ExtractedLink(url="https://example.com/about", anchor_text="About duplicate"),
            ExtractedLink(url="mailto:info@example.com", anchor_text="Mail"),
            ExtractedLink(url="https://example.com/contact", anchor_text="Contact"),
        ],
        canonical="https://example.com/post",
        html_length=100,
        text_length=9,
        meta_description="",
        link_density=0.1,
        list_stats=(0, 0.0),
    )

    dummy_loop = _DummyLoop([extraction_result])
    monkeypatch.setattr(worker_module.asyncio, "get_running_loop", lambda: dummy_loop)
    monkeypatch.setattr(worker_module, "build_quality_features", lambda result, url: {
        "word_count": 2,
        "longest_block": 10,
        "link_density": result.link_density,
        "short_word_ratio": 0.2,
        "repetition_penalty": 0.1,
        "unique_word_ratio": 0.9,
        "quality_confidence": 0.92,
        "extraction_method": "heuristic|sentence_rule",
    })
    monkeypatch.setattr(worker_module, "make_page_decision", lambda features: {
        "content_quality": "A",
        "content_score": 95,
        "skip_indexing": False,
    })

    @asynccontextmanager
    async def _fake_transaction():
        yield object()

    monkeypatch.setattr(worker_module, "in_transaction", _fake_transaction)

    page = _DummyPage(url="https://example.com/post")

    async def _fake_update_or_create(url, defaults, using_db):
        for key, value in defaults.items():
            setattr(page, key, value)
        return page, True

    monkeypatch.setattr(worker_module.CrawledPage, "update_or_create", _fake_update_or_create)

    async def _fake_metadata_update_or_create(*args, **kwargs):
        return {}, True

    async def _fake_page_decision_update_or_create(*args, **kwargs):
        return {}, True

    async def _fake_analytics_update_or_create(*args, **kwargs):
        return {}, True

    monkeypatch.setattr(worker_module.PageMetadata, "update_or_create", _fake_metadata_update_or_create)
    monkeypatch.setattr(worker_module.PageMetadataAnalytics, "update_or_create", _fake_analytics_update_or_create)
    monkeypatch.setattr(worker_module.PageDecision, "update_or_create", _fake_page_decision_update_or_create)

    captured = {}

    class _FakeOutboundLink:
        def __init__(self, source_page, target_url, is_internal, anchor_text):
            self.source_page = source_page
            self.target_url = target_url
            self.is_internal = is_internal
            self.anchor_text = anchor_text

        @classmethod
        async def bulk_create(cls, instances, ignore_conflicts, using_db):
            captured["instances"] = instances
            captured["ignore_conflicts"] = ignore_conflicts
            captured["using_db"] = using_db

    monkeypatch.setattr(worker_module, "OutboundLink", _FakeOutboundLink)

    enqueued_links = []

    async def _fake_enqueue_url(link_url, source_id, depth, task_kind="PAGE"):
        _ = task_kind
        enqueued_links.append((link_url, source_id, depth))

    queue.enqueue_url = _fake_enqueue_url

    task = FrontierTask(id=10, url="https://example.com/post", source_id=0, depth=0, priority=1)

    await worker.process_url(task)

    assert captured["ignore_conflicts"] is True
    assert len(captured["instances"]) == 2
    assert {item.target_url for item in captured["instances"]} == {
        "https://example.com/about",
        "https://example.com/contact",
    }
    assert enqueued_links == [
        ("https://example.com/about", 0, 1),
        ("https://example.com/contact", 0, 1),
    ]
    parsed_payload = worker.mongo.saved_parsed_payloads[-1]
    metadata = parsed_payload["kwargs"]["metadata"]
    assert metadata["quality_confidence"] == 0.92
    assert metadata["extraction_method"] == "heuristic|sentence_rule"
    assert metadata["is_exact_duplicate"] is False
    assert metadata["duplicate_of_page_id"] is None


@pytest.mark.anyio
async def test_process_url_fallbacks_when_anchor_text_column_missing(monkeypatch):
    queue = _DummyQueue()
    worker = Worker(queue=queue, mongo=_DummyMongo(), worker_id=9)
    worker.robots_handler = _DummyRobots()

    async def _fake_fetch(url):
        return FetchResult(status_code=200, content="<html><body>links</body></html>", skipped=False)

    worker._fetch = _fake_fetch

    extraction_result = ExtractionResult(
        title="Valid title",
        text="body text",
        links=[
            ExtractedLink(url="https://example.com/about", anchor_text="About"),
            ExtractedLink(url="https://example.com/contact", anchor_text="Contact"),
        ],
        canonical="https://example.com/post",
        html_length=100,
        text_length=9,
        meta_description="",
        link_density=0.1,
        list_stats=(0, 0.0),
    )

    dummy_loop = _DummyLoop([extraction_result])
    monkeypatch.setattr(worker_module.asyncio, "get_running_loop", lambda: dummy_loop)
    monkeypatch.setattr(worker_module, "build_quality_features", lambda result, url: {
        "word_count": 2,
        "longest_block": 10,
        "link_density": result.link_density,
        "short_word_ratio": 0.2,
        "repetition_penalty": 0.1,
        "unique_word_ratio": 0.9,
        "quality_confidence": 0.92,
        "extraction_method": "heuristic|sentence_rule",
    })
    monkeypatch.setattr(worker_module, "make_page_decision", lambda features: {
        "content_quality": "A",
        "content_score": 95,
        "skip_indexing": False,
    })

    captured = {}

    class _FakeConn:
        async def execute_many(self, query, values):
            captured["query"] = query
            captured["values"] = values

    @asynccontextmanager
    async def _fake_transaction():
        yield _FakeConn()

    monkeypatch.setattr(worker_module, "in_transaction", _fake_transaction)

    page = _DummyPage(url="https://example.com/post")

    async def _fake_update_or_create(url, defaults, using_db):
        return page, True

    monkeypatch.setattr(worker_module.CrawledPage, "update_or_create", _fake_update_or_create)

    async def _fake_metadata_update_or_create(*args, **kwargs):
        return {}, True

    async def _fake_page_decision_update_or_create(*args, **kwargs):
        return {}, True

    async def _fake_analytics_update_or_create(*args, **kwargs):
        return {}, True

    monkeypatch.setattr(worker_module.PageMetadata, "update_or_create", _fake_metadata_update_or_create)
    monkeypatch.setattr(worker_module.PageMetadataAnalytics, "update_or_create", _fake_analytics_update_or_create)
    monkeypatch.setattr(worker_module.PageDecision, "update_or_create", _fake_page_decision_update_or_create)

    class _FakeOutboundLink:
        def __init__(self, source_page, target_url, is_internal, anchor_text):
            self.source_page = source_page
            self.source_page_id = source_page.id
            self.target_url = target_url
            self.is_internal = is_internal
            self.anchor_text = anchor_text

        @classmethod
        async def bulk_create(cls, instances, ignore_conflicts, using_db):
            raise OperationalError('column "anchor_text" of relation "outbound_links" does not exist')

    monkeypatch.setattr(worker_module, "OutboundLink", _FakeOutboundLink)

    task = FrontierTask(id=11, url="https://example.com/post", source_id=0, depth=0, priority=1)

    await worker.process_url(task)

    assert "anchor_text" not in captured["query"]
    assert len(captured["values"]) == 2
    assert captured["values"][0][0] == "https://example.com/about"
    assert captured["values"][0][3] == 1


@pytest.mark.anyio
async def test_process_url_marks_duplicate_with_canonical_reference(monkeypatch):
    queue = _DummyQueue()
    mongo = _DummyMongo()
    worker = Worker(queue=queue, mongo=mongo, worker_id=9)
    worker.robots_handler = _DummyRobots()

    async def _fake_fetch(url):
        return FetchResult(status_code=200, content="<html><body>same</body></html>", skipped=False)

    worker._fetch = _fake_fetch

    extraction_result = ExtractionResult(
        title="Duplicate",
        text="same text",
        links=[],
        canonical="https://example.com/post",
        html_length=100,
        text_length=9,
        meta_description="",
        link_density=0.1,
        list_stats=(0, 0.0),
    )

    dummy_loop = _DummyLoop([extraction_result])
    monkeypatch.setattr(worker_module.asyncio, "get_running_loop", lambda: dummy_loop)
    monkeypatch.setattr(worker_module, "build_quality_features", lambda result, url: {
        "word_count": 2,
        "longest_block": 8,
        "link_density": 0.1,
        "short_word_ratio": 0.2,
        "repetition_penalty": 0.1,
        "unique_word_ratio": 0.8,
    })
    monkeypatch.setattr(worker_module, "make_page_decision", lambda features: {
        "content_quality": "A",
        "content_score": 95,
        "skip_indexing": False,
    })

    async def _fake_exact_duplicate(**kwargs):
        return 44

    async def _fake_near_duplicate(**kwargs):
        return None

    monkeypatch.setattr(worker, "_find_exact_duplicate_page_id", _fake_exact_duplicate)
    monkeypatch.setattr(worker, "_find_near_duplicate", _fake_near_duplicate)

    @asynccontextmanager
    async def _fake_transaction():
        yield object()

    monkeypatch.setattr(worker_module, "in_transaction", _fake_transaction)

    page = _DummyPage(url="https://example.com/post")

    async def _fake_update_or_create(url, defaults, using_db):
        return page, True

    captured_metadata = {}

    async def _fake_metadata_update_or_create(page, defaults, using_db):
        captured_metadata.update(defaults)
        return defaults, True

    monkeypatch.setattr(worker_module.CrawledPage, "update_or_create", _fake_update_or_create)
    monkeypatch.setattr(worker_module.PageMetadata, "update_or_create", _fake_metadata_update_or_create)
    async def _fake_analytics_update_or_create(*args, **kwargs):
        return {}, True

    monkeypatch.setattr(worker_module.PageMetadataAnalytics, "update_or_create", _fake_analytics_update_or_create)
    async def _fake_page_decision_update_or_create(*args, **kwargs):
        return {}, True

    monkeypatch.setattr(worker_module.PageDecision, "update_or_create", _fake_page_decision_update_or_create)

    task = FrontierTask(id=1, url="https://example.com/post", source_id=0, depth=0, priority=1)
    await worker.process_url(task)

    payload = mongo.saved_parsed_payloads[0]["args"]
    assert payload[1] == ""
    assert captured_metadata["skip_indexing"] is True
    assert captured_metadata["is_exact_duplicate"] is True
    assert captured_metadata["duplicate_of_page_id"] == 44

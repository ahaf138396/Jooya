from dataclasses import dataclass

import pytest

import crawler.worker as worker_module
from crawler.storage.radar_queue_manager import FrontierTask
from crawler.worker import FetchResult, Worker


class _DummyQueue:
    def __init__(self):
        self.max_depth = 2
        self.done_calls = []
        self.enqueued = []

    async def mark_done(self, task_id, status_code):
        self.done_calls.append((task_id, status_code))

    async def enqueue_url(self, link_url, source_id, depth, task_kind="PAGE"):
        self.enqueued.append((link_url, source_id, depth))


class _DummyMongo:
    def __init__(self):
        self.saved_pages = []
        self.saved_parsed = []

    async def save_page(self, *args):
        self.saved_pages.append(args)

    async def save_parsed_text(self, *args, **kwargs):
        self.saved_parsed.append((args, kwargs))


class _DummyRobots:
    async def is_allowed(self, url):
        return True


@dataclass(frozen=True)
class _FakeXmlResult:
    document_kind: str
    discovered_urls: list[str]
    title: str
    text: str


@pytest.mark.anyio
async def test_process_url_uses_xml_path_and_bypasses_html_parser(monkeypatch):
    queue = _DummyQueue()
    mongo = _DummyMongo()
    worker = Worker(queue=queue, mongo=mongo, worker_id=12)
    worker.robots_handler = _DummyRobots()

    async def _fake_load_policy(url):
        return None

    async def _fake_wait_policy(task, policy):
        return False

    async def _fake_update_policy(policy, fetch_result):
        return None

    worker._load_domain_policy = _fake_load_policy
    worker._wait_or_reschedule_for_domain_policy = _fake_wait_policy
    worker._update_domain_policy_after_fetch = _fake_update_policy

    async def _fake_fetch(url):
        return FetchResult(
            status_code=200,
            content="<?xml version='1.0'?><urlset><url><loc>https://example.com/a</loc></url></urlset>",
            skipped=False,
            document_kind="sitemap_xml",
        )

    async def _should_not_extract(*args, **kwargs):
        raise AssertionError("HTML extractor should not be called for XML documents")

    monkeypatch.setattr(worker, "_fetch", _fake_fetch)
    monkeypatch.setattr(worker, "_extract_page", _should_not_extract)
    monkeypatch.setattr(worker_module, "parse_xml_document", lambda content, kind: _FakeXmlResult(
        document_kind=kind,
        discovered_urls=["https://example.com/a", "https://example.com/b"],
        title="Sitemap",
        text="xml:sitemap",
    ))

    task = FrontierTask(id=44, url="https://example.com/sitemap.xml", source_id=5, depth=0, priority=1)
    await worker.process_url(task)

    assert queue.done_calls == [(44, 200)]
    assert queue.enqueued == [
        ("https://example.com/a", 5, 0),
        ("https://example.com/b", 5, 0),
    ]
    assert mongo.saved_pages
    assert mongo.saved_parsed

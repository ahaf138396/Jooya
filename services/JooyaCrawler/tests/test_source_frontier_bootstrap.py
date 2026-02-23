from datetime import datetime, timedelta, timezone

import pytest

from crawler.storage.source_frontier_bootstrap import SourceFrontierBootstrapper


class RecordingQueue:
    def __init__(self, rows):
        self.pool = DummyPool(rows)
        self.calls = []

    async def enqueue_url(self, url, **kwargs):
        self.calls.append((url, kwargs))


class DummyConn:
    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, query):
        return self.rows


class AcquireContext:
    def __init__(self, rows):
        self.rows = rows

    async def __aenter__(self):
        return DummyConn(self.rows)

    async def __aexit__(self, exc_type, exc, tb):
        return False


class DummyPool:
    def __init__(self, rows):
        self.rows = rows

    def acquire(self):
        return AcquireContext(self.rows)


@pytest.mark.anyio
async def test_bootstrap_prefers_sitemap_and_falls_back_to_seed(monkeypatch):
    rows = [
        {"id": 1, "seed_url": "https://example.com", "sitemap_url": "https://example.com/sitemap.xml"},
        {"id": 2, "seed_url": "https://fallback.com", "sitemap_url": None},
    ]
    queue = RecordingQueue(rows)

    async def _no_policy(domain):
        return None

    monkeypatch.setattr(
        "crawler.storage.source_frontier_bootstrap.DomainCrawlPolicy.get_or_none",
        _no_policy,
    )

    bootstrapper = SourceFrontierBootstrapper(queue, sitemap_recrawl_seconds=1800)
    report = await bootstrapper.enqueue_active_source_seeds()

    assert report.total_sources == 2
    assert report.sources_with_sitemap == 1
    assert report.enqueued == 2
    assert report.failed == 0

    sitemap_call = queue.calls[0]
    assert sitemap_call[0] == "https://example.com/sitemap.xml"
    assert sitemap_call[1]["task_kind"] == "SITEMAP_INDEX"
    assert sitemap_call[1]["priority"] == 100
    assert sitemap_call[1]["scheduled_for"] is None

    fallback_call = queue.calls[1]
    assert fallback_call[0] == "https://fallback.com/"
    assert fallback_call[1]["task_kind"] == "PAGE"
    assert fallback_call[1]["scheduled_for"] is None


@pytest.mark.anyio
async def test_bootstrap_rejects_cross_domain_sitemap(monkeypatch):
    rows = [
        {"id": 3, "seed_url": "https://good.com", "sitemap_url": "https://evil.com/sitemap.xml"},
    ]
    queue = RecordingQueue(rows)

    async def _no_policy(domain):
        return None

    monkeypatch.setattr(
        "crawler.storage.source_frontier_bootstrap.DomainCrawlPolicy.get_or_none",
        _no_policy,
    )

    bootstrapper = SourceFrontierBootstrapper(queue, sitemap_recrawl_seconds=1800)
    report = await bootstrapper.enqueue_active_source_seeds()

    assert report.enqueued == 0
    assert report.failed == 1
    assert queue.calls == []


@pytest.mark.anyio
async def test_bootstrap_respects_domain_policy_limits_and_next_allowed(monkeypatch):
    rows = [
        {"id": 4, "seed_url": "https://next.com", "sitemap_url": "https://next.com/sitemap.xml"},
        {"id": 5, "seed_url": "https://blocked.com", "sitemap_url": "https://blocked.com/sitemap.xml"},
    ]
    queue = RecordingQueue(rows)

    class Policy:
        def __init__(self, daily_limit, next_allowed_at):
            self.daily_limit = daily_limit
            self.next_allowed_at = next_allowed_at

    future = datetime.now(timezone.utc) + timedelta(hours=2)

    async def _policy(domain):
        if domain == "next.com":
            return Policy(100, future)
        if domain == "blocked.com":
            return Policy(0, None)
        return None

    monkeypatch.setattr(
        "crawler.storage.source_frontier_bootstrap.DomainCrawlPolicy.get_or_none",
        _policy,
    )

    bootstrapper = SourceFrontierBootstrapper(queue, sitemap_recrawl_seconds=60)
    report = await bootstrapper.enqueue_active_source_seeds()

    assert report.enqueued == 1
    assert report.failed == 1
    scheduled_for = queue.calls[0][1]["scheduled_for"]
    assert scheduled_for >= future


def test_sitemap_schedule_helper_applies_recrawl_only_for_non_initial_seed():
    bootstrapper = SourceFrontierBootstrapper(queue=None, sitemap_recrawl_seconds=30)

    assert bootstrapper._resolve_sitemap_schedule_for_bootstrap(initial_seed=True) is None

    delayed = bootstrapper._resolve_sitemap_schedule_for_bootstrap(initial_seed=False)
    assert delayed is not None
    assert delayed > datetime.now(timezone.utc)

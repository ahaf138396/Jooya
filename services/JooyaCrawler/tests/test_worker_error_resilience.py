from types import SimpleNamespace

import pytest
from tortoise.exceptions import IntegrityError

from crawler.worker import Worker


@pytest.mark.anyio
async def test_create_crawl_error_log_safe_does_not_raise(monkeypatch):
    worker = Worker(queue=None, mongo=None, worker_id=91)

    async def broken_create(*args, **kwargs):
        raise RuntimeError("db is down")

    monkeypatch.setattr("crawler.worker.CrawlErrorLog.create", broken_create)

    await worker._create_crawl_error_log_safe(
        url="https://example.com",
        status_code=500,
        error_message="boom",
    )


@pytest.mark.anyio
async def test_upsert_crawled_page_retries_on_integrity_error(monkeypatch):
    worker = Worker(queue=None, mongo=None, worker_id=92)
    calls = {"count": 0}

    async def flaky_update_or_create(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise IntegrityError("duplicate key value violates unique constraint")
        return SimpleNamespace(url=kwargs["url"]), False

    monkeypatch.setattr("crawler.worker.CrawledPage.update_or_create", flaky_update_or_create)

    page = await worker._upsert_crawled_page(
        conn=object(),
        url="https://example.com/page",
        status_code=200,
        title="Hello",
        content_preview="World",
    )

    assert page.url == "https://example.com/page"
    assert calls["count"] == 2


@pytest.mark.anyio
async def test_handle_error_does_not_raise_when_queue_operations_fail(monkeypatch):
    class BrokenQueue:
        async def reschedule(self, *args, **kwargs):
            raise RuntimeError("reschedule failed")

        async def mark_terminal_failed(self, *args, **kwargs):
            raise RuntimeError("mark terminal failed")

    worker = Worker(queue=BrokenQueue(), mongo=None, worker_id=93)

    async def broken_create(*args, **kwargs):
        raise RuntimeError("log write failed")

    monkeypatch.setattr("crawler.worker.CrawlErrorLog.create", broken_create)

    task = SimpleNamespace(id=123, url="https://example.com/error")
    await worker._handle_error(task, RuntimeError("boom"), 500)

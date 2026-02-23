import httpx
import pytest

from crawler.monitoring.metrics_server import SKIPPED_LARGE_BODIES, SKIPPED_NON_HTML
from crawler.worker import DEFAULT_MAX_DOWNLOAD_BYTES, Worker, FetchResult, _load_max_download_bytes


@pytest.mark.anyio
async def test_fetch_skips_non_html_content():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "application/json"},
            json={"ok": True},
        )

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=1)

    before = SKIPPED_NON_HTML.labels(worker="1")._value.get()

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com/api")

    assert isinstance(result, FetchResult)
    assert result.skipped is True
    assert result.skip_reason == "unsupported_content"
    assert SKIPPED_NON_HTML.labels(worker="1")._value.get() == before + 1


@pytest.mark.anyio
async def test_fetch_skips_large_bodies(monkeypatch):
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "text/html"},
            content=b"x" * 50,
        )

    # Force a very small download limit
    monkeypatch.setattr("crawler.worker.MAX_DOWNLOAD_BYTES", 10)

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=2)

    before = SKIPPED_LARGE_BODIES.labels(worker="2")._value.get()

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com/large")

    assert isinstance(result, FetchResult)
    assert result.skipped is True
    assert result.skip_reason == "body_too_large"
    assert SKIPPED_LARGE_BODIES.labels(worker="2")._value.get() == before + 1


@pytest.mark.anyio
async def test_fetch_returns_html_body():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text="<html><body>Hello</body></html>",
        )

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=3)

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com")

    assert isinstance(result, FetchResult)
    assert result.skipped is False
    assert "Hello" in result.content


@pytest.mark.anyio
async def test_fetch_allows_xml_content_and_tags_document_kind():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "application/xml"},
            text="<?xml version='1.0'?><urlset><url><loc>https://example.com/p</loc></url></urlset>",
        )

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=4)

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com/sitemap.xml")

    assert isinstance(result, FetchResult)
    assert result.skipped is False
    assert result.document_kind == "sitemap_xml"
    assert "urlset" in result.content


@pytest.mark.anyio
async def test_fetch_allows_feed_mime_and_tags_feed_kind():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "application/rss+xml"},
            text="<?xml version='1.0'?><rss><channel><title>News</title></channel></rss>",
        )

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=5)

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com/feed")

    assert isinstance(result, FetchResult)
    assert result.skipped is False
    assert result.document_kind == "feed_xml"


@pytest.mark.anyio
async def test_fetch_detects_sitemap_when_content_type_is_text_plain():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "text/plain"},
            text="<?xml version='1.0'?><urlset><url><loc>https://example.com/p</loc></url></urlset>",
        )

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=6)

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com/sitemap.xml")

    assert isinstance(result, FetchResult)
    assert result.skipped is False
    assert result.document_kind == "sitemap_xml"


@pytest.mark.anyio
async def test_fetch_detects_sitemap_body_even_with_html_content_type():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            headers={"Content-Type": "text/html"},
            text="<?xml version='1.0'?><sitemapindex><sitemap><loc>https://example.com/s1.xml</loc></sitemap></sitemapindex>",
        )

    transport = httpx.MockTransport(handler)
    worker = Worker(queue=None, mongo=None, worker_id=7)

    async with httpx.AsyncClient(transport=transport) as client:
        worker.client = client
        result = await worker._fetch("http://example.com/page")

    assert isinstance(result, FetchResult)
    assert result.skipped is False
    assert result.document_kind == "sitemap_xml"


def test_load_max_download_bytes_from_env_bytes(monkeypatch):
    monkeypatch.setenv("MAX_DOWNLOAD_BYTES", "4096")
    monkeypatch.delenv("MAX_DOWNLOAD_MB", raising=False)

    assert _load_max_download_bytes() == 4096


def test_load_max_download_bytes_from_env_mb(monkeypatch):
    monkeypatch.delenv("MAX_DOWNLOAD_BYTES", raising=False)
    monkeypatch.setenv("MAX_DOWNLOAD_MB", "1.5")

    assert _load_max_download_bytes() == int(1.5 * 1024 * 1024)


def test_load_max_download_bytes_invalid_value_falls_back(monkeypatch):
    monkeypatch.setenv("MAX_DOWNLOAD_BYTES", "0")
    monkeypatch.setenv("MAX_DOWNLOAD_MB", "4")

    assert _load_max_download_bytes() == DEFAULT_MAX_DOWNLOAD_BYTES

import httpx

from radar.domain.models import Source, SourceKind
from radar.domain.services.discovery_service import DiscoveryService


def make_source(**overrides):
    return Source(
        id=overrides.get("id", 1),
        name="Example",
        kind=overrides.get("kind", SourceKind.WEBSITE),
        seed_url=overrides.get("seed_url", "https://example.com"),
        sitemap_url=overrides.get("sitemap_url"),
        priority=0,
        is_active=True,
        crawl_policy={},
    )


def test_generate_seed_urls_for_website_adds_common_paths():
    service = DiscoveryService()
    source = make_source(id=10, seed_url="https://example.com")

    seeds = service.generate_seed_urls(source)

    assert "https://example.com" in seeds
    assert "https://example.com/news" in seeds
    assert "https://example.com/blog" in seeds
    assert len(seeds) == len(set(seeds))


def test_normalize_and_filter_urls_removes_external_hosts():
    service = DiscoveryService()
    source = make_source(seed_url="https://example.com")

    urls = [
        "https://example.com/page",
        "https://other.com/page",
        "/relative",
    ]

    normalized = service.normalize_and_filter_urls(urls, source)

    assert "https://example.com/page" in normalized
    assert "https://example.com/relative" in normalized
    assert all(url.startswith("https://example.com") for url in normalized)


def test_discover_from_sitemap_parses_urls_and_filters_host():
    sitemap_xml = """
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc>https://example.com/a</loc></url>
        <url><loc>https://external.com/b</loc></url>
    </urlset>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=sitemap_xml)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    service = DiscoveryService(http_client=client)
    source = make_source()

    urls = service.discover_from_sitemap(source)

    assert urls == ["https://example.com/a"]
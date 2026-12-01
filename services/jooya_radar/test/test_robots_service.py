from datetime import datetime, timedelta, timezone

import httpx

from radar.domain.models import RobotsCache
from radar.domain.services.robots_service import RobotsService


class FakeRobotsRepo:
    def __init__(self) -> None:
        self.cache: dict[str, RobotsCache] = {}

    def get_by_host(self, host: str):
        return self.cache.get(host)

    def upsert(self, cache: RobotsCache) -> RobotsCache:
        self.cache[cache.host] = cache
        return cache

    def hosts_needing_refresh(self, now: datetime):
        return [host for host, cache in self.cache.items() if cache.expires_at is None or cache.expires_at <= now]


def make_client(text: str, status_code: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, text=text)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_refresh_robots_for_host_stores_cache_and_delay():
    repo = FakeRobotsRepo()
    client = make_client(
        """
    User-agent: *
    Disallow: /private
    Crawl-delay: 8
    """
    )
    service = RobotsService(repo, client)

    cache = service.refresh_robots_for_host("example.com")

    assert cache.host == "example.com"
    assert cache.robots_txt is not None
    assert cache.is_valid is True
    assert cache.crawl_delay == 8
    assert repo.cache["example.com"].expires_at > datetime.now(timezone.utc)


def test_is_allowed_uses_cached_rules_and_refreshes_when_expired():
    repo = FakeRobotsRepo()
    cache = RobotsCache(
        host="example.com",
        robots_txt="User-agent: JooyaBot/1.0\nDisallow: /private",
        fetched_at=datetime.now(timezone.utc) - timedelta(days=1),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        is_valid=True,
    )
    repo.cache["example.com"] = cache

    client = make_client("User-agent: *\nAllow: /")
    service = RobotsService(repo, client)

    disallowed = service.is_allowed("https://example.com/private/data")
    assert disallowed is False  # The cached JooyaBot rule disallows /private.

    previous_fetched_at = cache.fetched_at

    # Expire the cache to force refresh
    cache.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    allowed = service.is_allowed("https://example.com/any")
    assert allowed is True
    assert repo.cache["example.com"].fetched_at > previous_fetched_at


def test_is_allowed_fetches_http_robots_then_falls_back_from_https():
    repo = FakeRobotsRepo()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "https":
            return httpx.Response(404, text="missing")
        return httpx.Response(200, text="User-agent: *\nDisallow: /private")

    service = RobotsService(repo, httpx.Client(transport=httpx.MockTransport(handler)))

    assert service.is_allowed("http://example.com/public") is True
    assert service.is_allowed("http://example.com/private") is False


def test_is_allowed_fetches_https_robots_for_https_url():
    repo = FakeRobotsRepo()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "https":
            return httpx.Response(200, text="User-agent: *\nDisallow: /secure")
        return httpx.Response(200, text="User-agent: *\nAllow: /")

    service = RobotsService(repo, httpx.Client(transport=httpx.MockTransport(handler)))

    assert service.is_allowed("https://secure.example.com/secure") is False


def test_is_allowed_fetch_failure_both_schemes_honors_policy(monkeypatch):
    repo = FakeRobotsRepo()

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))

    monkeypatch.setenv("ROBOTS_FETCH_FAILURE_POLICY", "strict")
    strict_service = RobotsService(repo, client)
    assert strict_service.is_allowed("https://down.example.com/any") is False

    monkeypatch.setenv("ROBOTS_FETCH_FAILURE_POLICY", "permissive")
    permissive_service = RobotsService(FakeRobotsRepo(), client)
    assert permissive_service.is_allowed("https://down.example.com/any") is True

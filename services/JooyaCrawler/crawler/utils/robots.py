import anyio
import asyncio
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional
from collections import OrderedDict
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from crawler.monitoring.metrics_server import (
    ROBOTS_FETCH_ERRORS,
)


class RobotsFailMode(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    RETRY = "RETRY"


class RobotsReason(str, Enum):
    ALLOW_RULE = "ALLOW_RULE"
    DISALLOW_RULE = "DISALLOW_RULE"
    FETCH_ERROR = "FETCH_ERROR"
    PARSE_ERROR = "PARSE_ERROR"
    MISSING_ROBOTS = "MISSING_ROBOTS"


@dataclass(frozen=True)
class RobotsResult:
    allowed: bool
    reason: str
    source: str
    fetched_at: Optional[datetime]
    error: Optional[str] = None
    crawl_delay: Optional[float] = None

    def __bool__(self) -> bool:
        """Preserve the historical bool contract of ``is_allowed`` callers."""
        return self.allowed


@dataclass(frozen=True)
class _RobotsCacheEntry:
    parser: Optional[RobotFileParser]
    fetched_at: datetime
    expires_at: datetime
    source: str
    reason: str
    error: Optional[str] = None
    crawl_delay: Optional[float] = None


class LRUCache:
    def __init__(self, capacity: int = 5000):
        self.capacity = capacity
        self.cache = OrderedDict()

    def get(self, key):
        if key not in self.cache:
            return None
        self.cache.move_to_end(key)
        return self.cache[key]

    def put(self, key, value):
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value
        if len(self.cache) > self.capacity:
            self.cache.popitem(last=False)


# Global unified cache
_ROBOTS_CACHE = LRUCache(capacity=5000)
_ROBOTS_LOCK = asyncio.Lock()


def _reset_robots_cache_for_tests():
    _ROBOTS_CACHE.cache.clear()


def _load_robots_fail_mode() -> RobotsFailMode:
    raw = (os.getenv("ROBOTS_FAIL_MODE", RobotsFailMode.DENY.value) or "").strip().upper()
    try:
        return RobotsFailMode(raw)
    except ValueError:
        return RobotsFailMode.DENY


class RobotsHandler:
    def __init__(self, client, user_agent: str, cache_ttl: timedelta = timedelta(hours=24), rate_limiter=None):
        self.client = client
        self.user_agent = user_agent
        self.cache_ttl = cache_ttl
        self.error_cache_ttl = timedelta(seconds=int(os.getenv("ROBOTS_ERROR_CACHE_TTL_SECONDS", "300")))
        self.fail_mode = _load_robots_fail_mode()
        self.retry_backoff_seconds = float(os.getenv("ROBOTS_RETRY_BACKOFF_SECONDS", "0.2"))
        self.rate_limiter = rate_limiter

    async def is_allowed(self, url: str) -> RobotsResult:
        now = datetime.now(timezone.utc)
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if not domain:
                return RobotsResult(
                    allowed=True,
                    reason=RobotsReason.MISSING_ROBOTS.value,
                    source="URL_PARSE",
                    fetched_at=now,
                    error=None,
                )

            robots_url = f"{parsed.scheme or 'http'}://{domain}/robots.txt"
            entry = await self._get_parser(domain, robots_url)

            if entry.parser is None:
                allowed = self._resolve_error_policy(entry.reason)
                return RobotsResult(
                    allowed=allowed,
                    reason=entry.reason,
                    source=entry.source,
                    fetched_at=entry.fetched_at,
                    error=entry.error,
                    crawl_delay=entry.crawl_delay,
                )

            allowed = entry.parser.can_fetch(self.user_agent, url)
            return RobotsResult(
                allowed=allowed,
                reason=RobotsReason.ALLOW_RULE.value if allowed else RobotsReason.DISALLOW_RULE.value,
                source=entry.source,
                fetched_at=entry.fetched_at,
                error=None,
                crawl_delay=entry.crawl_delay,
            )
        except Exception as exc:
            return RobotsResult(
                allowed=self._resolve_error_policy(RobotsReason.FETCH_ERROR.value),
                reason=RobotsReason.FETCH_ERROR.value,
                source="EXCEPTION",
                fetched_at=now,
                error=str(exc),
            )

    def _resolve_error_policy(self, reason: str) -> bool:
        if reason == RobotsReason.MISSING_ROBOTS.value:
            return True

        if self.fail_mode == RobotsFailMode.ALLOW:
            return True
        if self.fail_mode == RobotsFailMode.DENY:
            return False
        # RETRY mode only reaches here after retry exhaustion.
        return False

    async def _get_parser(self, domain: str, robots_url: str) -> _RobotsCacheEntry:
        now = datetime.now(timezone.utc)

        async with _ROBOTS_LOCK:
            cached = _ROBOTS_CACHE.get(domain)
            if cached and cached.expires_at > now:
                return _RobotsCacheEntry(
                    parser=cached.parser,
                    fetched_at=cached.fetched_at,
                    expires_at=cached.expires_at,
                    source="CACHE",
                    reason=cached.reason,
                    error=cached.error,
                    crawl_delay=cached.crawl_delay,
                )

        entry = await self._fetch_robots_with_policy(robots_url)
        if entry.crawl_delay is not None and self.rate_limiter is not None:
            try:
                await self.rate_limiter.set_robots_crawl_delay(domain, entry.crawl_delay)
            except Exception:
                pass

        async with _ROBOTS_LOCK:
            _ROBOTS_CACHE.put(domain, entry)

        return entry

    async def _fetch_robots_with_policy(self, robots_url: str) -> _RobotsCacheEntry:
        first = await self._fetch_robots_once(robots_url)
        if (
            self.fail_mode == RobotsFailMode.RETRY
            and first.parser is None
            and first.reason in {RobotsReason.FETCH_ERROR.value, RobotsReason.PARSE_ERROR.value}
        ):
            await anyio.sleep(self.retry_backoff_seconds)
            second = await self._fetch_robots_once(robots_url)
            return second
        return first

    def _extract_crawl_delay(self, parser: RobotFileParser) -> Optional[float]:
        for agent in (self.user_agent, "*"):
            try:
                delay = parser.crawl_delay(agent)
            except Exception:
                delay = None
            if delay is not None:
                return float(delay)
        return None

    async def _fetch_robots_once(self, robots_url: str) -> _RobotsCacheEntry:
        fetched_at = datetime.now(timezone.utc)
        try:
            response = await self.client.get(
                robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=5.0,
            )
            if response.status_code in (403, 404) or response.status_code >= 500:
                return _RobotsCacheEntry(
                    parser=None,
                    fetched_at=fetched_at,
                    expires_at=fetched_at + self.cache_ttl,
                    source="NETWORK",
                    reason=RobotsReason.MISSING_ROBOTS.value,
                    error=f"http_status={response.status_code}",
                )

            parser = RobotFileParser()
            try:
                text = response.text or ""
                parser.parse(text.splitlines())
            except Exception as exc:
                return _RobotsCacheEntry(
                    parser=None,
                    fetched_at=fetched_at,
                    expires_at=fetched_at + self.error_cache_ttl,
                    source="NETWORK",
                    reason=RobotsReason.PARSE_ERROR.value,
                    error=str(exc),
                )

            return _RobotsCacheEntry(
                parser=parser,
                fetched_at=fetched_at,
                expires_at=fetched_at + self.cache_ttl,
                source="NETWORK",
                reason=RobotsReason.ALLOW_RULE.value,
                error=None,
                crawl_delay=self._extract_crawl_delay(parser),
            )
        except Exception as exc:
            ROBOTS_FETCH_ERRORS.inc()
            return _RobotsCacheEntry(
                parser=None,
                fetched_at=fetched_at,
                expires_at=fetched_at + self.error_cache_ttl,
                source="NETWORK",
                reason=RobotsReason.FETCH_ERROR.value,
                error=str(exc),
            )

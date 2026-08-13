from __future__ import annotations

import asyncio
import math
import os
import time
import uuid
from dataclasses import dataclass
from typing import Optional

from loguru import logger

try:
    import redis.asyncio as redis
    from redis.exceptions import NoScriptError, RedisError
except ImportError:  # pragma: no cover
    redis = None
    NoScriptError = Exception

from crawler.utils.url_utils import get_domain


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    delay_seconds: float = 0.0
    reason: str = "allowed"
    token: Optional[str] = None


@dataclass(frozen=True)
class DomainHealthDecision:
    paused: bool
    delay_seconds: float = 0.0
    reason: str = "healthy"


class DomainRateLimiter:
    """Redis-backed per-domain rate limiter and in-flight semaphore.

    State is keyed by normalized domain under ``rate:domain:{domain}`` so all
    crawler workers share the same atomic scheduling, backoff, robots delay and
    active-connection counters.
    """

    _ACQUIRE_SCRIPT = """
local base = KEYS[1]
local now_ms = tonumber(ARGV[1])
local default_delay_ms = tonumber(ARGV[2])
local max_concurrency = tonumber(ARGV[3])
local lease_ms = tonumber(ARGV[4])
local token = ARGV[5]

local policy_key = base .. ':policy'
local sem_key = base .. ':semaphore'
local next_key = base .. ':next_allowed_ms'
local backoff_key = base .. ':backoff_until_ms'
local paused_key = base .. ':paused_until_ms'

local robots_delay_ms = tonumber(redis.call('HGET', policy_key, 'robots_delay_ms') or '0')
local latency_delay_ms = tonumber(redis.call('HGET', policy_key, 'latency_delay_ms') or '0')
local effective_delay_ms = math.max(default_delay_ms, robots_delay_ms, latency_delay_ms)
local backoff_until_ms = tonumber(redis.call('GET', backoff_key) or '0')
local paused_until_ms = tonumber(redis.call('GET', paused_key) or '0')
local next_allowed_ms = tonumber(redis.call('GET', next_key) or '0')
redis.call('ZREMRANGEBYSCORE', sem_key, '-inf', now_ms)
local active = tonumber(redis.call('ZCARD', sem_key) or '0')

local wait_ms = 0
if paused_until_ms > now_ms then return {0, paused_until_ms - now_ms, active, effective_delay_ms, 1} end
if backoff_until_ms > now_ms then wait_ms = math.max(wait_ms, backoff_until_ms - now_ms) end
if next_allowed_ms > now_ms then wait_ms = math.max(wait_ms, next_allowed_ms - now_ms) end
if active >= max_concurrency then
  local oldest = redis.call('ZRANGE', sem_key, 0, 0, 'WITHSCORES')
  if oldest[2] then wait_ms = math.max(wait_ms, tonumber(oldest[2]) - now_ms) else wait_ms = math.max(wait_ms, lease_ms) end
end

if wait_ms > 0 then
  return {0, wait_ms, active, effective_delay_ms, 0}
end

redis.call('SET', next_key, now_ms + effective_delay_ms, 'PX', math.max(effective_delay_ms * 2, 1000))
redis.call('ZADD', sem_key, now_ms + lease_ms, token)
redis.call('PEXPIRE', sem_key, lease_ms * 2)
return {1, 0, active + 1, effective_delay_ms, 0}
"""

    def __init__(
        self,
        redis_url: str,
        *,
        default_delay_seconds: float = 1.0,
        max_concurrency: int = 3,
        lease_seconds: float = 60.0,
    ):
        self.redis_url = redis_url
        self.default_delay_ms = max(1, int(default_delay_seconds * 1000))
        self.max_concurrency = max(1, int(max_concurrency))
        self.lease_ms = max(1000, int(lease_seconds * 1000))
        self.key_ttl_seconds = max(60, int(os.getenv("DOMAIN_RATE_LIMIT_KEY_TTL_SECONDS", "86400")))
        self.circuit_window_seconds = max(60, int(os.getenv("DOMAIN_CIRCUIT_WINDOW_SECONDS", "600")))
        self.circuit_min_requests = max(1, int(os.getenv("DOMAIN_CIRCUIT_MIN_REQUESTS", "10")))
        self.circuit_error_ratio = max(0.0, min(1.0, float(os.getenv("DOMAIN_CIRCUIT_ERROR_RATIO", "0.8"))))
        self.circuit_pause_seconds = max(1, int(os.getenv("DOMAIN_CIRCUIT_PAUSE_SECONDS", "3600")))
        self.success_reset_threshold = max(1, int(os.getenv("DOMAIN_BACKOFF_SUCCESS_RESET_THRESHOLD", "3")))
        self.latency_throttle_threshold_ms = max(1, int(float(os.getenv("DOMAIN_LATENCY_THROTTLE_THRESHOLD_SECONDS", "2.0")) * 1000))
        self.latency_recovery_threshold_ms = max(1, int(float(os.getenv("DOMAIN_LATENCY_RECOVERY_THRESHOLD_SECONDS", "1.2")) * 1000))
        self.latency_delay_multiplier = max(1.0, float(os.getenv("DOMAIN_LATENCY_DELAY_MULTIPLIER", "2.0")))
        self._client = None
        self._acquire_sha: Optional[str] = None
        self._unavailable = False
        self._connect_lock = asyncio.Lock()

    async def connect(self) -> None:
        if redis is None:
            self._unavailable = True
            logger.warning("redis package is unavailable; centralized crawler rate limiting is bypassed in this process")
            return

        if self._client is None:
            async with self._connect_lock:
                if self._client is None:
                    client = redis.from_url(self.redis_url, encoding="utf-8", decode_responses=True)
                    try:
                        self._acquire_sha = await client.script_load(self._ACQUIRE_SCRIPT)
                    except (OSError, RedisError, RuntimeError) as exc:
                        self._unavailable = True
                        logger.warning(
                            "Redis-backed crawler rate limiter is unavailable; "
                            "centralized rate limiting is bypassed in this process: {}",
                            exc,
                        )
                        return
                    self._client = client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            self._acquire_sha = None

    def domain_key(self, domain: str) -> str:
        # استفاده از Hash Tag {domain} برای تضمین قرارگیری کلیدها در یک 슬اٹ (Redis Cluster)
        return f"rate:domain:{{{domain}}}"

    async def acquire(self, url: str) -> RateLimitDecision:
        await self.connect()
        if self._unavailable or self._client is None:
            return RateLimitDecision(allowed=True, reason="bypassed")

        domain = get_domain(url)
        if not domain:
            return RateLimitDecision(allowed=True, reason="invalid_domain")

        token = str(uuid.uuid4())
        now_ms = int(time.time() * 1000)  # اصلاح: زمان Unix Epoch به‌جای asyncio relative time
        key = self.domain_key(domain)

        try:
            result = await self._client.evalsha(
                self._acquire_sha, # type: ignore
                1,
                key,
                now_ms,
                self.default_delay_ms,
                self.max_concurrency,
                self.lease_ms,
                token,
            )
        except NoScriptError:
            self._acquire_sha = await self._client.script_load(self._ACQUIRE_SCRIPT)
            result = await self._client.evalsha(
                self._acquire_sha,
                1,
                key,
                now_ms,
                self.default_delay_ms,
                self.max_concurrency,
                self.lease_ms,
                token,
            )

        allowed = bool(int(result[0]))
        await self._expire_domain_keys(self.domain_key(domain))
        if allowed:
            return RateLimitDecision(allowed=True, token=token, reason="allowed")

        return RateLimitDecision(
            allowed=False,
            delay_seconds=max(1.0, float(result[1]) / 1000.0),
            reason="domain_rate_limited",
        )

    async def release(self, url: str, token: Optional[str]) -> None:
        if not token or self._client is None:
            return
        domain = get_domain(url)
        if domain:
            base = self.domain_key(domain)
            await self._client.zrem(f"{base}:semaphore", token)
            await self._expire_domain_keys(base)

    async def set_robots_crawl_delay(self, domain: str, delay_seconds: Optional[float]) -> None:
        if delay_seconds is None or delay_seconds < 0:
            return
        await self.connect()
        if self._unavailable or self._client is None:
            return
        base = self.domain_key(domain)
        await self._client.hset(
            f"{base}:policy",
            mapping={"robots_delay_ms": int(delay_seconds * 1000)},
        )
        await self._expire_domain_keys(base)

    async def register_response(
        self,
        url: str,
        status_code: Optional[int],
        latency_seconds: float = 0.0,
    ) -> DomainHealthDecision:
        """Record domain health after a fetch and return any pause/throttle decision.

        Workers call this after every network fetch.  The method therefore must
        be safe when Redis is unavailable and must always return a
        ``DomainHealthDecision`` so the worker can update metrics without
        crashing.
        """
        if status_code is None:
            return DomainHealthDecision(paused=False, reason="no_status")
        await self.connect()
        if self._unavailable or self._client is None:
            return DomainHealthDecision(paused=False, reason="bypassed")

        domain = get_domain(url)
        if not domain:
            return DomainHealthDecision(paused=False, reason="invalid_domain")

        base = self.domain_key(domain)
        latency_ms = max(0, int(latency_seconds * 1000))

        if 200 <= status_code < 400:
            await self._client.delete(f"{base}:backoff_failures")
            if latency_ms >= self.latency_throttle_threshold_ms:
                delay_ms = max(self.default_delay_ms, int(self.default_delay_ms * self.latency_delay_multiplier))
                await self._client.hset(f"{base}:policy", mapping={"latency_delay_ms": delay_ms})
                await self._expire_domain_keys(base)
                return DomainHealthDecision(
                    paused=True,
                    delay_seconds=delay_ms / 1000.0,
                    reason="latency_throttle",
                )
            if latency_ms and latency_ms <= self.latency_recovery_threshold_ms:
                await self._client.hset(f"{base}:policy", mapping={"latency_delay_ms": 0})
            await self._expire_domain_keys(base)
            return DomainHealthDecision(paused=False, reason="healthy")

        if status_code not in {429, 503}:
            await self._expire_domain_keys(base)
            return DomainHealthDecision(paused=False, reason="non_retryable_status")

        failures = await self._client.incr(f"{base}:backoff_failures")
        delay = min(
            float(os.getenv("DOMAIN_BACKOFF_MAX_SECONDS", "900")),
            float(os.getenv("DOMAIN_BACKOFF_BASE_SECONDS", "30")) * (2 ** min(failures - 1, 8)),
        )
        now_ms = int(time.time() * 1000)
        until_ms = int(now_ms + delay * 1000)
        await self._client.set(f"{base}:backoff_until_ms", until_ms, ex=math.ceil(delay))
        await self._expire_domain_keys(base)
        logger.warning("Applied adaptive backoff for domain={} status={} delay={}s", domain, status_code, delay)
        return DomainHealthDecision(paused=True, delay_seconds=delay, reason="adaptive_backoff")

    async def _expire_domain_keys(self, base: str) -> None:
        if self._client is None:
            return
        keys = (
            f"{base}:policy",
            f"{base}:semaphore",
            f"{base}:next_allowed_ms",
            f"{base}:backoff_failures",
            f"{base}:backoff_until_ms",
            f"{base}:paused_until_ms",
        )
        for key in keys:
            await self._client.expire(key, self.key_ttl_seconds)

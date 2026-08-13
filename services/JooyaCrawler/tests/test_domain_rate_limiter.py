import time

import pytest

from crawler.utils.domain_rate_limiter import DomainHealthDecision, DomainRateLimiter


class FakeRedis:
    def __init__(self):
        self.hashes = {}
        self.values = {}
        self.expirations = []
        self.deleted = []
        self.incr_values = {}

    async def hset(self, key, mapping):
        self.hashes.setdefault(key, {}).update(mapping)

    async def set(self, key, value, ex=None, px=None):
        self.values[key] = value
        self.expirations.append((key, ex, px))

    async def get(self, key):
        return self.values.get(key)

    async def incr(self, key):
        self.incr_values[key] = self.incr_values.get(key, 0) + 1
        return self.incr_values[key]

    async def delete(self, *keys):
        self.deleted.extend(keys)
        for key in keys:
            self.values.pop(key, None)
            self.incr_values.pop(key, None)

    async def expire(self, key, ttl):
        self.expirations.append((key, ttl, None))
        return True


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_register_response_returns_healthy_decision_and_expires_state(anyio_backend):
    limiter = DomainRateLimiter("redis://localhost:6379")
    redis = FakeRedis()
    limiter._client = redis

    decision = await limiter.register_response("https://example.com/a", 200, 0.2)

    assert decision == DomainHealthDecision(paused=False, reason="healthy")
    assert "rate:domain:{example.com}:backoff_failures" in redis.deleted
    assert ("rate:domain:{example.com}:policy", limiter.key_ttl_seconds, None) in redis.expirations


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_register_response_applies_backoff_for_retryable_status(anyio_backend, monkeypatch):
    monkeypatch.setenv("DOMAIN_BACKOFF_BASE_SECONDS", "5")
    monkeypatch.setenv("DOMAIN_BACKOFF_MAX_SECONDS", "60")
    limiter = DomainRateLimiter("redis://localhost:6379")
    redis = FakeRedis()
    limiter._client = redis

    decision = await limiter.register_response("https://example.com/a", 429, 0.2)

    assert decision.paused is True
    assert decision.reason == "adaptive_backoff"
    assert decision.delay_seconds == 5
    assert int(redis.values["rate:domain:{example.com}:backoff_until_ms"]) > int(time.time() * 1000)


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_register_response_updates_latency_delay(anyio_backend):
    limiter = DomainRateLimiter("redis://localhost:6379", default_delay_seconds=1.0)
    redis = FakeRedis()
    limiter._client = redis

    decision = await limiter.register_response("https://example.com/a", 200, 3.0)

    assert decision.paused is True
    assert decision.reason == "latency_throttle"
    assert decision.delay_seconds == 2.0
    assert redis.hashes["rate:domain:{example.com}:policy"]["latency_delay_ms"] == 2000

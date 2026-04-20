from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import pytest

from crawler.storage.radar_queue_manager import FrontierTask
from crawler.parsing.domain_profiles import DomainPruneProfile
from crawler.parsing.html_extractor import ExtractionResult
from crawler.worker import FetchResult, Worker
import crawler.worker as worker_module
from crawler.utils.robots import RobotsFailMode


class _NoopTx:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, exc_type, exc, tb):
        return False




class _DummyMongo:
    async def save_page(self, *args, **kwargs):
        return None

    async def save_parsed_text(self, *args, **kwargs):
        return None


class _DummyRobots:
    fail_mode = RobotsFailMode.ALLOW

    async def is_allowed(self, url):
        return True


class _RescheduleQueue:
    max_depth = 0

    def __init__(self):
        self.reschedule_calls = []
        self.done_calls = []

    async def reschedule(self, task_id, **kwargs):
        self.reschedule_calls.append((task_id, kwargs))
        return True

    async def mark_done(self, task_id, status_code):
        self.done_calls.append((task_id, status_code))


@dataclass
class _FakePolicy:
    domain: str
    min_delay_ms: int = 1000
    daily_limit: int = 100
    crawled_today: int = 0
    counter_date: date | None = None
    last_crawled_at: datetime | None = None
    next_allowed_at: datetime | None = None


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_process_url_reschedules_when_domain_next_allowed_at_is_in_future(monkeypatch, anyio_backend):
    queue = _RescheduleQueue()
    worker = Worker(queue=queue, mongo=_DummyMongo(), worker_id=1)
    worker.robots_handler = _DummyRobots()

    policy = _FakePolicy(
        domain="example.com",
        next_allowed_at=datetime.now(timezone.utc) + timedelta(seconds=120),
    )

    async def _fake_get_or_create(**kwargs):
        assert kwargs["domain"] == "example.com"
        return policy, True

    monkeypatch.setattr(worker_module.DomainCrawlPolicy, "get_or_create", _fake_get_or_create)

    async def _should_not_fetch(url):
        raise AssertionError("_fetch must not be called when task is rescheduled")

    worker._fetch = _should_not_fetch

    task = FrontierTask(id=11, url="https://example.com/page", source_id=0, depth=0, priority=1)
    await worker.process_url(task)

    assert len(queue.reschedule_calls) == 1
    task_id, kwargs = queue.reschedule_calls[0]
    assert task_id == 11
    assert kwargs["delay_seconds"] >= 1
    assert queue.done_calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_update_domain_policy_after_fetch_enforces_daily_limit(monkeypatch, anyio_backend):
    worker = Worker(queue=_RescheduleQueue(), mongo=_DummyMongo(), worker_id=2)
    policy = _FakePolicy(
        domain="example.com",
        min_delay_ms=2000,
        daily_limit=2,
        crawled_today=1,
        last_crawled_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )

    async def _fake_register(_conn, **kwargs):
        now = kwargs["now"]
        return {
            "domain": "example.com",
            "min_delay_ms": 2000,
            "daily_limit": 2,
            "counter_date": now.date(),
            "crawled_today": 2,
            "last_crawled_at": now,
            "next_allowed_at": (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0),
        }

    monkeypatch.setattr(worker_module, "register_successful_fetch", _fake_register)
    monkeypatch.setattr(worker_module, "in_transaction", _NoopTx)

    await worker._update_domain_policy_after_fetch(
        policy,
        FetchResult(status_code=200, content="<html></html>", skipped=False),
    )

    assert policy.last_crawled_at is not None
    assert policy.crawled_today == 2
    assert policy.next_allowed_at is not None
    tomorrow_start = (policy.last_crawled_at + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    assert policy.next_allowed_at >= tomorrow_start


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_update_domain_policy_after_fetch_skips_on_request_error(anyio_backend):
    worker = Worker(queue=_RescheduleQueue(), mongo=_DummyMongo(), worker_id=3)
    policy = _FakePolicy(domain="example.com", crawled_today=4)

    await worker._update_domain_policy_after_fetch(
        policy,
        FetchResult(status_code=0, content=None, skipped=False, error=RuntimeError("boom")),
    )

    assert policy.crawled_today == 4
    assert policy.last_crawled_at is None
    assert policy.next_allowed_at is None


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_update_domain_policy_rollover_at_midnight(monkeypatch, anyio_backend):
    worker = Worker(queue=_RescheduleQueue(), mongo=_DummyMongo(), worker_id=4)
    policy = _FakePolicy(
        domain="example.com",
        min_delay_ms=500,
        daily_limit=10,
        crawled_today=7,
        counter_date=date(2025, 1, 1),
    )

    async def _fake_register(_conn, **kwargs):
        assert kwargs["domain"] == "example.com"
        return {
            "domain": "example.com",
            "min_delay_ms": 500,
            "daily_limit": 10,
            "counter_date": date(2025, 1, 2),
            "crawled_today": 1,
            "last_crawled_at": kwargs["now"],
            "next_allowed_at": kwargs["now"] + timedelta(milliseconds=500),
        }

    monkeypatch.setattr(worker_module, "register_successful_fetch", _fake_register)
    monkeypatch.setattr(worker_module, "in_transaction", _NoopTx)

    await worker._update_domain_policy_after_fetch(
        policy,
        FetchResult(status_code=200, content="<html></html>", skipped=False),
    )

    assert policy.counter_date == date(2025, 1, 2)
    assert policy.crawled_today == 1


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_update_domain_policy_concurrent_update_is_atomic(monkeypatch, anyio_backend):
    worker = Worker(queue=_RescheduleQueue(), mongo=_DummyMongo(), worker_id=5)
    policy = _FakePolicy(domain="example.com", min_delay_ms=200, daily_limit=20)

    state = {
        "counter_date": date(2025, 1, 2),
        "crawled_today": 0,
    }
    lock = worker_module.asyncio.Lock()

    async def _fake_register(_conn, **kwargs):
        async with lock:
            state["counter_date"] = date(2025, 1, 3)
            state["crawled_today"] += 1
            now = kwargs["now"]
            return {
                "domain": "example.com",
                "min_delay_ms": 200,
                "daily_limit": 20,
                "counter_date": state["counter_date"],
                "crawled_today": state["crawled_today"],
                "last_crawled_at": now,
                "next_allowed_at": now + timedelta(milliseconds=200),
            }

    monkeypatch.setattr(worker_module, "register_successful_fetch", _fake_register)
    monkeypatch.setattr(worker_module, "in_transaction", _NoopTx)

    await worker_module.asyncio.gather(
        worker._update_domain_policy_after_fetch(
            policy,
            FetchResult(status_code=200, content="<html></html>", skipped=False),
        ),
        worker._update_domain_policy_after_fetch(
            policy,
            FetchResult(status_code=200, content="<html></html>", skipped=False),
        ),
    )

    assert state["crawled_today"] == 2


@pytest.mark.anyio
@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_extract_page_passes_domain_profile_to_page_processor(monkeypatch, anyio_backend):
    worker = Worker(queue=_RescheduleQueue(), mongo=_DummyMongo(), worker_id=7)
    worker.inference_mode = "gpu"

    captured = {}

    def _fake_process_page_sync(html, base_url, debug_audit=False, domain_profile=None):
        captured["domain_profile"] = domain_profile
        return ExtractionResult(
            title="",
            text="ok",
            links=[],
            canonical="",
            html_length=len(html),
            text_length=2,
            meta_description="",
            link_density=0.0,
            list_stats=(0, 0.0),
        )

    monkeypatch.setattr(worker_module, "process_page_sync", _fake_process_page_sync)

    profile = DomainPruneProfile(id_selectors=("#sidebar",))
    result = await worker._extract_page("<html></html>", "https://example.com", domain_profile=profile)

    assert result.text == "ok"
    assert captured["domain_profile"] == profile

    worker_module.shutdown_process_pool()

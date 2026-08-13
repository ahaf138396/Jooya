from __future__ import annotations

import pytest
from redis.exceptions import ResponseError

from crawler.queues.redis_streams_queue_adapter import RedisStreamsQueueAdapter
from crawler.schemas.messages import CrawlTaskMessage


class FakeRedis:
    def __init__(self):
        self.groups: set[tuple[str, str]] = set()
        self.xadd_calls = []
        self.xack_calls = []
        self.xreadgroup_response = []
        self.xautoclaim_response = (b"0-0", [], [])
        self.xreadgroup_exception = None
        self.xautoclaim_exception = None

    async def xgroup_create(self, *, name, groupname, id, mkstream):
        _ = (id, mkstream)
        group = (name, groupname)
        if group in self.groups:
            raise ResponseError("BUSYGROUP Consumer Group name already exists")
        self.groups.add(group)

    async def xadd(self, *, name, fields, maxlen=None, approximate=False):
        self.xadd_calls.append((name, fields, maxlen, approximate))
        return b"1700000000000-0"

    async def xreadgroup(self, *, groupname, consumername, streams, count, block):
        self.xreadgroup_call = (groupname, consumername, streams, count, block)
        if self.xreadgroup_exception is not None:
            raise self.xreadgroup_exception
        return self.xreadgroup_response

    async def xack(self, stream_key, group_name, message_id):
        self.xack_calls.append((stream_key, group_name, message_id))
        return 1

    async def xautoclaim(self, *, name, groupname, consumername, min_idle_time, start_id, count):
        self.xautoclaim_call = (name, groupname, consumername, min_idle_time, start_id, count)
        if self.xautoclaim_exception is not None:
            raise self.xautoclaim_exception
        return self.xautoclaim_response


def make_task(**overrides):
    values = {
        "task_id": "task-1",
        "url": "https://example.com/a",
        "domain": "example.com",
    }
    values.update(overrides)
    return CrawlTaskMessage(**values)


def test_crawl_task_message_round_trips_bytes_and_strings():
    task = make_task(metadata={"source": "test"})

    assert CrawlTaskMessage.from_redis_dict({b"payload": task.to_redis_dict()["payload"]}) == task
    assert CrawlTaskMessage.from_redis_dict({"payload": task.to_redis_dict()["payload"]}) == task


@pytest.mark.anyio
async def test_enqueue_serializes_payload_and_returns_string_message_id():
    redis = FakeRedis()
    adapter = RedisStreamsQueueAdapter(redis)
    task = make_task()

    message_id = await adapter.enqueue("stream:crawler", task)

    assert message_id == "1700000000000-0"
    assert redis.xadd_calls == [("stream:crawler", task.to_redis_dict(), 100_000, True)]


@pytest.mark.anyio
async def test_dequeue_parses_messages_without_eager_group_creation():
    redis = FakeRedis()
    task = make_task(priority=99)
    redis.xreadgroup_response = [
        (b"stream:crawler", [(b"1700000000001-0", task.to_redis_dict())])
    ]
    adapter = RedisStreamsQueueAdapter(redis)

    messages = await adapter.dequeue("stream:crawler", "crawler-workers", "worker-1", count=5, block_ms=100)

    assert messages == [("1700000000001-0", task)]
    assert ("stream:crawler", "crawler-workers") not in redis.groups
    assert redis.xreadgroup_call == (
        "crawler-workers",
        "worker-1",
        {"stream:crawler": ">"},
        5,
        100,
    )


@pytest.mark.anyio
async def test_ack_delegates_to_xack():
    redis = FakeRedis()
    adapter = RedisStreamsQueueAdapter(redis)

    acked = await adapter.ack("stream:crawler", "crawler-workers", "1700000000001-0")

    assert acked == 1
    assert redis.xack_calls == [("stream:crawler", "crawler-workers", "1700000000001-0")]


@pytest.mark.anyio
async def test_claim_pending_tasks_uses_xautoclaim_and_increments_retry_count():
    redis = FakeRedis()
    task = make_task(retry_count=2)
    redis.xautoclaim_response = (
        b"0-0",
        [(b"1700000000001-0", task.to_redis_dict())],
        [],
    )
    adapter = RedisStreamsQueueAdapter(redis)

    claimed = await adapter.claim_pending_tasks("stream:crawler", "crawler-workers", "worker-2")

    assert len(claimed) == 1
    assert claimed[0][0] == "1700000000001-0"
    assert claimed[0][1].retry_count == 3
    assert redis.xautoclaim_call == (
        "stream:crawler",
        "crawler-workers",
        "worker-2",
        60_000,
        "0-0",
        10,
    )


@pytest.mark.anyio
async def test_move_to_dlq_adds_failure_metadata_and_acks_original_message():
    redis = FakeRedis()
    adapter = RedisStreamsQueueAdapter(redis)
    task = make_task()

    dlq_id = await adapter.move_to_dlq(
        "stream:crawler",
        "stream:crawler:dlq",
        "crawler-workers",
        "1700000000001-0",
        task,
        "max retries exceeded",
    )

    assert dlq_id == "1700000000000-0"
    assert redis.xadd_calls[0][0] == "stream:crawler:dlq"
    assert task.metadata["error_reason"] == "max retries exceeded"
    assert task.metadata["original_message_id"] == "1700000000001-0"
    assert redis.xack_calls == [("stream:crawler", "crawler-workers", "1700000000001-0")]


@pytest.mark.anyio
async def test_dequeue_creates_group_lazily_on_nogroup():
    redis = FakeRedis()
    redis.xreadgroup_exception = ResponseError("NOGROUP No such key or consumer group")
    adapter = RedisStreamsQueueAdapter(redis)

    messages = await adapter.dequeue("stream:crawler", "crawler-workers", "worker-1")

    assert messages == []
    assert ("stream:crawler", "crawler-workers") in redis.groups


@pytest.mark.anyio
async def test_claim_pending_tasks_creates_group_lazily_on_nogroup():
    redis = FakeRedis()
    redis.xautoclaim_exception = ResponseError("NOGROUP No such key or consumer group")
    adapter = RedisStreamsQueueAdapter(redis)

    claimed = await adapter.claim_pending_tasks("stream:crawler", "crawler-workers", "worker-2")

    assert claimed == []
    assert ("stream:crawler", "crawler-workers") in redis.groups


@pytest.mark.anyio
async def test_parse_messages_skips_poison_payloads(caplog):
    redis = FakeRedis()
    valid_task = make_task()
    redis.xreadgroup_response = [
        (
            b"stream:crawler",
            [
                (b"1700000000001-0", {b"payload": b"not-json"}),
                (b"1700000000002-0", valid_task.to_redis_dict()),
            ],
        )
    ]
    adapter = RedisStreamsQueueAdapter(redis)

    messages = await adapter.dequeue("stream:crawler", "crawler-workers", "worker-1")

    assert messages == [("1700000000002-0", valid_task)]
    assert "Failed to parse payload" in caplog.text

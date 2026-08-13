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
        self.xpending_range_response = []
        self.xclaim_response = []

    async def xgroup_create(self, *, name, groupname, id, mkstream):
        _ = (id, mkstream)
        group = (name, groupname)
        if group in self.groups:
            raise ResponseError("BUSYGROUP Consumer Group name already exists")
        self.groups.add(group)

    async def xadd(self, *, name, fields):
        self.xadd_calls.append((name, fields))
        return b"1700000000000-0"

    async def xreadgroup(self, *, groupname, consumername, streams, count, block):
        self.xreadgroup_call = (groupname, consumername, streams, count, block)
        return self.xreadgroup_response

    async def xack(self, stream_key, group_name, message_id):
        self.xack_calls.append((stream_key, group_name, message_id))
        return 1

    async def xpending_range(self, *, name, groupname, min, max, count):
        self.xpending_range_call = (name, groupname, min, max, count)
        return self.xpending_range_response

    async def xclaim(self, *, name, groupname, consumername, min_idle_time, message_ids):
        self.xclaim_call = (name, groupname, consumername, min_idle_time, message_ids)
        return self.xclaim_response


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
    assert redis.xadd_calls == [("stream:crawler", task.to_redis_dict())]


@pytest.mark.anyio
async def test_dequeue_ensures_group_and_parses_messages():
    redis = FakeRedis()
    task = make_task(priority=99)
    redis.xreadgroup_response = [
        (b"stream:crawler", [(b"1700000000001-0", task.to_redis_dict())])
    ]
    adapter = RedisStreamsQueueAdapter(redis)

    messages = await adapter.dequeue("stream:crawler", "crawler-workers", "worker-1", count=5, block_ms=100)

    assert messages == [("1700000000001-0", task)]
    assert ("stream:crawler", "crawler-workers") in redis.groups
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
async def test_claim_pending_tasks_filters_idle_messages_and_increments_retry_count():
    redis = FakeRedis()
    task = make_task(retry_count=2)
    redis.xpending_range_response = [
        {"message_id": b"1700000000001-0", "idle": 61_000},
        {"message_id": b"1700000000002-0", "idle": 500},
    ]
    redis.xclaim_response = [(b"1700000000001-0", task.to_redis_dict())]
    adapter = RedisStreamsQueueAdapter(redis)

    claimed = await adapter.claim_pending_tasks("stream:crawler", "crawler-workers", "worker-2")

    assert len(claimed) == 1
    assert claimed[0][0] == "1700000000001-0"
    assert claimed[0][1].retry_count == 3
    assert redis.xclaim_call[-1] == [b"1700000000001-0"]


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

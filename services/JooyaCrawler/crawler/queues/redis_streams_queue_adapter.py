from __future__ import annotations

import logging
import time
from typing import Any

import redis.asyncio as aioredis
from redis.exceptions import ResponseError

from crawler.schemas.messages import CrawlTaskMessage

logger = logging.getLogger(__name__)


class RedisStreamsQueueAdapter:
    """Async Redis Streams queue adapter for crawler task delivery.

    The adapter uses consumer groups for at-least-once delivery. Callers should
    acknowledge successfully processed messages with :meth:`ack`, periodically
    reclaim abandoned pending messages with :meth:`claim_pending_tasks`, and move
    poison messages to a DLQ with :meth:`move_to_dlq` once retry limits are hit.
    """

    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    async def ensure_consumer_group(self, stream_key: str, group_name: str) -> None:
        """Ensure the Redis Stream consumer group exists."""
        try:
            await self.redis.xgroup_create(
                name=stream_key,
                groupname=group_name,
                id="0",
                mkstream=True,
            )
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def enqueue(self, stream_key: str, task: CrawlTaskMessage) -> str:
        """Append a crawler task to a Redis Stream and return its message id."""
        message_id = await self.redis.xadd(name=stream_key, fields=task.to_redis_dict())
        return self._decode_redis_value(message_id)

    async def dequeue(
        self,
        stream_key: str,
        group_name: str,
        consumer_name: str,
        count: int = 1,
        block_ms: int = 2000,
    ) -> list[tuple[str, CrawlTaskMessage]]:
        """Read new tasks from a consumer group."""
        await self.ensure_consumer_group(stream_key, group_name)
        entries = await self.redis.xreadgroup(
            groupname=group_name,
            consumername=consumer_name,
            streams={stream_key: ">"},
            count=count,
            block=block_ms,
        )
        return self._parse_stream_entries(entries)

    async def ack(self, stream_key: str, group_name: str, message_id: str) -> int:
        """Acknowledge successful processing and remove a message from the PEL."""
        return await self.redis.xack(stream_key, group_name, message_id)

    async def claim_pending_tasks(
        self,
        stream_key: str,
        group_name: str,
        consumer_name: str,
        min_idle_time_ms: int = 60_000,
        count: int = 10,
    ) -> list[tuple[str, CrawlTaskMessage]]:
        """Claim stale pending tasks for recovery after worker crashes."""
        await self.ensure_consumer_group(stream_key, group_name)
        pending_info = await self.redis.xpending_range(
            name=stream_key,
            groupname=group_name,
            min="-",
            max="+",
            count=count,
        )
        message_ids = [
            item["message_id"]
            for item in pending_info or []
            if int(item.get("idle", 0)) >= min_idle_time_ms
        ]
        if not message_ids:
            return []

        claimed_messages = await self.redis.xclaim(
            name=stream_key,
            groupname=group_name,
            consumername=consumer_name,
            min_idle_time=min_idle_time_ms,
            message_ids=message_ids,
        )
        claimed_tasks = self._parse_messages(claimed_messages)
        for _, task in claimed_tasks:
            task.retry_count += 1
        return claimed_tasks

    async def move_to_dlq(
        self,
        stream_key: str,
        dlq_stream_key: str,
        group_name: str,
        message_id: str,
        task: CrawlTaskMessage,
        error_reason: str,
    ) -> str:
        """Move a poison task to a dead-letter stream and ACK the original."""
        task.metadata["error_reason"] = error_reason
        task.metadata["failed_at"] = time.time()
        task.metadata["original_stream"] = stream_key
        task.metadata["original_message_id"] = message_id

        dlq_message_id = await self.enqueue(dlq_stream_key, task)
        await self.ack(stream_key, group_name, message_id)
        logger.warning(
            "Task %s (URL: %s) moved to DLQ '%s'. Reason: %s",
            task.task_id,
            task.url,
            dlq_stream_key,
            error_reason,
        )
        return dlq_message_id

    @classmethod
    def _parse_stream_entries(cls, entries: list[tuple[Any, list[tuple[Any, dict[Any, Any]]]]]) -> list[tuple[str, CrawlTaskMessage]]:
        results: list[tuple[str, CrawlTaskMessage]] = []
        for _, messages in entries or []:
            results.extend(cls._parse_messages(messages))
        return results

    @classmethod
    def _parse_messages(cls, messages: list[tuple[Any, dict[Any, Any]]]) -> list[tuple[str, CrawlTaskMessage]]:
        results: list[tuple[str, CrawlTaskMessage]] = []
        for message_id, data in messages or []:
            results.append((cls._decode_redis_value(message_id), CrawlTaskMessage.from_redis_dict(data)))
        return results

    @staticmethod
    def _decode_redis_value(value: bytes | str) -> str:
        return value.decode("utf-8") if isinstance(value, bytes) else str(value)

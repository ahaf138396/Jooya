from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field


class CrawlTaskMessage(BaseModel):
    """Redis Streams payload contract for crawler tasks."""

    task_id: str
    url: str
    domain: str
    depth: int = 0
    priority: int = 10
    retry_count: int = 0
    scheduled_for: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: float = Field(default_factory=time.time)

    def to_redis_dict(self) -> dict[str, str]:
        """Serialize the message as string fields accepted by Redis Streams."""
        return {"payload": self.model_dump_json()}

    @classmethod
    def from_redis_dict(cls, data: dict[bytes | str, bytes | str]) -> "CrawlTaskMessage":
        """Deserialize a message from Redis Stream field data."""
        payload = data.get(b"payload")
        if payload is None:
            payload = data.get("payload")
        if payload is None:
            raise ValueError("Redis stream entry is missing required 'payload' field.")
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8")
        return cls.model_validate_json(payload)

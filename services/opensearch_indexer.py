"""OpenSearch indexing service for Jooya crawler documents.

The service is intentionally split into small, injectable pieces so production
can wire a real queue/client while tests can exercise the exact retry,
idempotency, and dead-letter behavior with fakes.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import logging
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Protocol, Sequence

from prometheus_client import Counter, Gauge, Histogram, start_http_server

LOGGER = logging.getLogger("jooya.opensearch_indexer")

SUCCESS_COUNT = Counter(
    "jooya_opensearch_index_success_total",
    "Documents successfully indexed into OpenSearch.",
    ["index"],
)
RETRY_COUNT = Counter(
    "jooya_opensearch_index_retry_total",
    "Retry attempts while indexing documents into OpenSearch.",
    ["index", "reason"],
)
FAILURE_COUNT = Counter(
    "jooya_opensearch_index_failure_total",
    "Documents sent to the indexer dead-letter path.",
    ["index", "reason"],
)
QUEUE_LAG = Gauge(
    "jooya_opensearch_indexer_queue_lag",
    "Indexer source queue lag, as reported by the queue consumer.",
)
BATCH_LATENCY = Histogram(
    "jooya_opensearch_indexer_batch_latency_seconds",
    "Latency for an OpenSearch bulk indexing batch.",
    ["index"],
)

TRANSIENT_STATUS_CODES = {408, 409, 425, 429, 500, 502, 503, 504}
DEFAULT_DLQ_PATH = "reports/opensearch-indexer-dead-letter.jsonl"


@dataclass(frozen=True)
class IndexerConfig:
    """Runtime configuration loaded from environment variables."""

    opensearch_url: str = "http://localhost:9200"
    opensearch_username: str | None = None
    opensearch_password: str | None = None
    opensearch_verify_certs: bool = True
    index_name: str = "jooya-documents"
    batch_size: int = 100
    poll_interval_seconds: float = 1.0
    flush_interval_seconds: float = 5.0
    max_attempts: int = 5
    initial_backoff_seconds: float = 0.25
    max_backoff_seconds: float = 10.0
    metrics_port: int | None = 9108
    queue_source: str = "stdin-jsonl"
    jsonl_queue_path: str | None = None
    dead_letter_path: str = DEFAULT_DLQ_PATH
    opensearch_timeout_seconds: int = 30

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "IndexerConfig":
        env = env or os.environ
        return cls(
            opensearch_url=env.get("OPENSEARCH_URL", "http://localhost:9200"),
            opensearch_username=env.get("OPENSEARCH_USERNAME") or None,
            opensearch_password=env.get("OPENSEARCH_PASSWORD") or None,
            opensearch_verify_certs=_env_bool(env.get("OPENSEARCH_VERIFY_CERTS"), default=True),
            index_name=env.get("OPENSEARCH_INDEX", "jooya-documents"),
            batch_size=_env_int(env.get("INDEXER_BATCH_SIZE"), default=100, minimum=1),
            poll_interval_seconds=_env_float(env.get("INDEXER_POLL_INTERVAL_SECONDS"), default=1.0, minimum=0.0),
            flush_interval_seconds=_env_float(env.get("INDEXER_FLUSH_INTERVAL_SECONDS"), default=5.0, minimum=0.1),
            max_attempts=_env_int(env.get("INDEXER_MAX_ATTEMPTS"), default=5, minimum=1),
            initial_backoff_seconds=_env_float(env.get("INDEXER_INITIAL_BACKOFF_SECONDS"), default=0.25, minimum=0.0),
            max_backoff_seconds=_env_float(env.get("INDEXER_MAX_BACKOFF_SECONDS"), default=10.0, minimum=0.0),
            metrics_port=_env_optional_int(env.get("INDEXER_METRICS_PORT")),
            queue_source=env.get("INDEXER_QUEUE_SOURCE", "stdin-jsonl"),
            jsonl_queue_path=env.get("INDEXER_JSONL_QUEUE_PATH") or None,
            dead_letter_path=env.get("INDEXER_DEAD_LETTER_PATH", DEFAULT_DLQ_PATH),
            opensearch_timeout_seconds=_env_int(env.get("OPENSEARCH_TIMEOUT_SECONDS"), default=30, minimum=1),
        )


@dataclass(frozen=True)
class QueueMessage:
    """A queue-delivered crawler event/document.

    ``payload`` may either be the document itself or an event envelope with a
    ``document`` field. ``message_id`` is used only for queue ack/nack logging;
    OpenSearch idempotency uses a deterministic ID derived from the document.
    """

    payload: Mapping[str, Any]
    message_id: str | None = None
    enqueued_at: datetime | None = None
    attempts: int = 0
    raw: str | None = None


@dataclass(frozen=True)
class DeadLetterRecord:
    message: QueueMessage
    reason: str
    error: str | None
    retryable: bool
    failed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_json(self) -> str:
        return json.dumps(
            {
                "message_id": self.message.message_id,
                "reason": self.reason,
                "error": self.error,
                "retryable": self.retryable,
                "failed_at": self.failed_at.isoformat(),
                "payload": self.message.payload,
                "raw": self.message.raw,
            },
            ensure_ascii=False,
            sort_keys=True,
        )


class QueueConsumer(Protocol):
    """Queue consumption contract expected by the indexer service."""

    def receive(self, max_messages: int, wait_seconds: float) -> list[QueueMessage]:
        """Return up to ``max_messages`` messages, waiting up to ``wait_seconds``."""

    def ack(self, messages: Sequence[QueueMessage]) -> None:
        """Mark messages as durably processed after successful bulk indexing."""

    def nack(self, messages: Sequence[QueueMessage], reason: str) -> None:
        """Release retryable messages back to the source queue."""

    def dead_letter(self, records: Sequence[DeadLetterRecord]) -> None:
        """Persist non-retryable or exhausted messages to a failure path."""

    def lag(self) -> float:
        """Return current queue lag/depth when known; otherwise 0."""


class JsonlQueueConsumer:
    """Simple production-safe JSONL queue adapter for files or stdin.

    Each line must be a JSON object. Supported shapes are either a direct
    document or an event envelope such as ``{"id": "msg-1", "document": {...}}``.
    This adapter is useful for replay jobs and containerized batch ingestion;
    higher-throughput deployments can provide another ``QueueConsumer`` with the
    same contract (SQS, Kafka, Redis streams, etc.).
    """

    def __init__(self, source_path: str | None, dead_letter_path: str = DEFAULT_DLQ_PATH) -> None:
        self.source_path = source_path
        self.dead_letter_path = Path(dead_letter_path)
        self._stream = open(source_path, "r", encoding="utf-8") if source_path else sys.stdin
        self._acked = 0
        self._nacked = 0

    def receive(self, max_messages: int, wait_seconds: float) -> list[QueueMessage]:
        messages: list[QueueMessage] = []
        deadline = time.monotonic() + wait_seconds
        while len(messages) < max_messages:
            line = self._stream.readline()
            if not line:
                if wait_seconds <= 0 or time.monotonic() >= deadline or self.source_path:
                    break
                time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
                continue
            raw = line.strip()
            if not raw:
                continue
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                bad_message = QueueMessage(payload={}, raw=raw)
                self.dead_letter([DeadLetterRecord(bad_message, "invalid_json", str(exc), retryable=False)])
                continue
            if not isinstance(payload, Mapping):
                bad_message = QueueMessage(payload={}, raw=raw)
                self.dead_letter([DeadLetterRecord(bad_message, "invalid_payload", "payload must be a JSON object", retryable=False)])
                continue
            messages.append(
                QueueMessage(
                    payload=payload,
                    message_id=str(payload.get("message_id") or payload.get("event_id") or payload.get("id") or ""),
                    enqueued_at=_parse_datetime(payload.get("enqueued_at")),
                    attempts=int(payload.get("attempts", 0) or 0),
                    raw=raw,
                )
            )
        return messages

    def ack(self, messages: Sequence[QueueMessage]) -> None:
        self._acked += len(messages)

    def nack(self, messages: Sequence[QueueMessage], reason: str) -> None:
        self._nacked += len(messages)
        LOGGER.warning(
            "messages_nacked",
            extra={"reason": reason, "count": len(messages), "message_ids": [m.message_id for m in messages]},
        )

    def dead_letter(self, records: Sequence[DeadLetterRecord]) -> None:
        if not records:
            return
        self.dead_letter_path.parent.mkdir(parents=True, exist_ok=True)
        with self.dead_letter_path.open("a", encoding="utf-8") as handle:
            for record in records:
                handle.write(record.to_json() + "\n")

    def lag(self) -> float:
        return 0.0


class OpenSearchIndexerService:
    """Consumes crawler documents and indexes them through OpenSearch bulk APIs."""

    def __init__(self, config: IndexerConfig, client: Any, queue: QueueConsumer, sleep: Any = time.sleep) -> None:
        self.config = config
        self.client = client
        self.queue = queue
        self.sleep = sleep

    def run_forever(self) -> None:
        LOGGER.info("opensearch_indexer_started", extra={"index": self.config.index_name})
        while True:
            processed = self.run_once()
            if processed == 0:
                self.sleep(self.config.poll_interval_seconds)

    def run_once(self) -> int:
        QUEUE_LAG.set(self.queue.lag())
        messages = self.queue.receive(self.config.batch_size, self.config.flush_interval_seconds)
        if not messages:
            return 0
        self._process_messages(messages)
        QUEUE_LAG.set(self.queue.lag())
        return len(messages)

    def _process_messages(self, messages: Sequence[QueueMessage]) -> None:
        valid: list[tuple[QueueMessage, str, Mapping[str, Any]]] = []
        dead_letters: list[DeadLetterRecord] = []
        for message in messages:
            try:
                document = extract_document(message.payload)
                document_id = deterministic_document_id(document)
            except ValueError as exc:
                dead_letters.append(DeadLetterRecord(message, "invalid_document", str(exc), retryable=False))
                continue
            valid.append((message, document_id, document))

        if dead_letters:
            self._dead_letter(dead_letters)

        if not valid:
            return

        pending = valid
        for attempt in range(1, self.config.max_attempts + 1):
            started = time.monotonic()
            try:
                result = self._bulk_upsert(pending)
            except Exception as exc:
                reason = classify_exception(exc)
                if is_retryable_exception(exc) and attempt < self.config.max_attempts:
                    self._record_retry(reason, len(pending), attempt, exc)
                    self.sleep(_backoff_delay(self.config, attempt))
                    continue
                records = [DeadLetterRecord(message, reason, str(exc), retryable=is_retryable_exception(exc)) for message, _, _ in pending]
                self._dead_letter(records)
                self.queue.nack([message for message, _, _ in pending], reason) if is_retryable_exception(exc) else None
                return
            finally:
                BATCH_LATENCY.labels(index=self.config.index_name).observe(time.monotonic() - started)

            successful, retryable, failed = self._partition_bulk_result(pending, result)
            if successful:
                self.queue.ack([message for message, _, _ in successful])
                SUCCESS_COUNT.labels(index=self.config.index_name).inc(len(successful))
            if failed:
                self._dead_letter(
                    [
                        DeadLetterRecord(message, reason, error, retryable=False)
                        for message, _doc_id, _document, reason, error in failed
                    ]
                )
            if not retryable:
                return
            if attempt >= self.config.max_attempts:
                self._dead_letter(
                    [
                        DeadLetterRecord(message, reason, error, retryable=True)
                        for message, _doc_id, _document, reason, error in retryable
                    ]
                )
                self.queue.nack([message for message, *_ in retryable], "max_attempts_exhausted")
                return
            self._record_retry("bulk_item_transient_failure", len(retryable), attempt, None)
            self.sleep(_backoff_delay(self.config, attempt))
            pending = [(message, doc_id, document) for message, doc_id, document, _reason, _error in retryable]

    def _bulk_upsert(self, items: Sequence[tuple[QueueMessage, str, Mapping[str, Any]]]) -> Mapping[str, Any]:
        body = build_bulk_upsert_body(self.config.index_name, [(doc_id, doc) for _msg, doc_id, doc in items])
        return self.client.bulk(body=body, request_timeout=self.config.opensearch_timeout_seconds)

    def _partition_bulk_result(
        self,
        items: Sequence[tuple[QueueMessage, str, Mapping[str, Any]]],
        result: Mapping[str, Any],
    ) -> tuple[
        list[tuple[QueueMessage, str, Mapping[str, Any]]],
        list[tuple[QueueMessage, str, Mapping[str, Any], str, str | None]],
        list[tuple[QueueMessage, str, Mapping[str, Any], str, str | None]],
    ]:
        response_items = result.get("items", [])
        if not result.get("errors"):
            return list(items), [], []
        successful = []
        retryable = []
        failed = []
        for item, response_item in zip(items, response_items):
            action_result = response_item.get("update") or response_item.get("index") or response_item.get("create") or {}
            status = int(action_result.get("status", 500))
            error = action_result.get("error")
            reason = _bulk_error_reason(error, status)
            error_text = json.dumps(error, ensure_ascii=False, sort_keys=True) if error else None
            if 200 <= status < 300:
                successful.append(item)
            elif status in TRANSIENT_STATUS_CODES:
                retryable.append((*item, reason, error_text))
            else:
                failed.append((*item, reason, error_text))
        if len(response_items) < len(items):
            for item in items[len(response_items):]:
                retryable.append((*item, "missing_bulk_item_response", None))
        return successful, retryable, failed

    def _record_retry(self, reason: str, count: int, attempt: int, error: Exception | None) -> None:
        RETRY_COUNT.labels(index=self.config.index_name, reason=reason).inc(count)
        LOGGER.warning(
            "opensearch_bulk_retry",
            extra={"reason": reason, "attempt": attempt, "count": count, "error": str(error) if error else None},
        )

    def _dead_letter(self, records: Sequence[DeadLetterRecord]) -> None:
        if not records:
            return
        self.queue.dead_letter(records)
        for record in records:
            FAILURE_COUNT.labels(index=self.config.index_name, reason=record.reason).inc()
            LOGGER.error(
                "opensearch_index_dead_letter",
                extra={
                    "message_id": record.message.message_id,
                    "reason": record.reason,
                    "retryable": record.retryable,
                    "error": record.error,
                },
            )


def build_opensearch_client(config: IndexerConfig) -> Any:
    """Initialize an OpenSearch client from environment-derived config."""

    opensearch_module = importlib.import_module("opensearchpy")
    http_auth = None
    if config.opensearch_username and config.opensearch_password:
        http_auth = (config.opensearch_username, config.opensearch_password)
    return opensearch_module.OpenSearch(
        hosts=[config.opensearch_url],
        http_auth=http_auth,
        verify_certs=config.opensearch_verify_certs,
        timeout=config.opensearch_timeout_seconds,
    )


def build_queue_consumer(config: IndexerConfig) -> QueueConsumer:
    if config.queue_source != "stdin-jsonl":
        raise ValueError(f"unsupported INDEXER_QUEUE_SOURCE={config.queue_source!r}; supported: stdin-jsonl")
    return JsonlQueueConsumer(config.jsonl_queue_path, config.dead_letter_path)


def extract_document(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    document = payload.get("document", payload)
    if not isinstance(document, Mapping):
        raise ValueError("document must be a JSON object")
    if not document:
        raise ValueError("document must not be empty")
    return document


def deterministic_document_id(document: Mapping[str, Any]) -> str:
    explicit_id = document.get("document_id") or document.get("id")
    if explicit_id:
        return str(explicit_id)
    url = document.get("canonical_url") or document.get("url")
    if url:
        return "url:" + hashlib.sha256(str(url).strip().lower().encode("utf-8")).hexdigest()
    content_key = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(content_key.encode("utf-8")).hexdigest()


def build_bulk_upsert_body(index_name: str, documents: Iterable[tuple[str, Mapping[str, Any]]]) -> str:
    lines: list[str] = []
    for document_id, document in documents:
        lines.append(json.dumps({"update": {"_index": index_name, "_id": document_id}}, separators=(",", ":")))
        lines.append(json.dumps({"doc": document, "doc_as_upsert": True}, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines) + "\n"


def is_retryable_exception(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status_code is not None:
        return int(status_code) in TRANSIENT_STATUS_CODES
    return exc.__class__.__name__ in {
        "ConnectionError",
        "ConnectionTimeout",
        "TransportError",
        "TimeoutError",
        "ReadTimeoutError",
        "SSLError",
    }


def classify_exception(exc: Exception) -> str:
    status_code = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status_code is not None:
        return f"opensearch_http_{status_code}"
    return exc.__class__.__name__


def configure_logging() -> None:
    logging.basicConfig(
        level=os.environ.get("INDEXER_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Consume Jooya crawler documents and bulk upsert them into OpenSearch.")
    parser.add_argument("--once", action="store_true", help="Process a single batch and exit.")
    args = parser.parse_args(argv)

    configure_logging()
    config = IndexerConfig.from_env()
    if config.metrics_port is not None:
        start_http_server(config.metrics_port)
    client = build_opensearch_client(config)
    queue = build_queue_consumer(config)
    service = OpenSearchIndexerService(config, client, queue)
    if args.once:
        return 0 if service.run_once() >= 0 else 1
    service.run_forever()
    return 0


def _bulk_error_reason(error: Any, status: int) -> str:
    if isinstance(error, Mapping):
        return str(error.get("type") or error.get("reason") or f"bulk_http_{status}")
    return f"bulk_http_{status}"


def _backoff_delay(config: IndexerConfig, attempt: int) -> float:
    return min(config.max_backoff_seconds, config.initial_backoff_seconds * (2 ** (attempt - 1)))


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        normalized = value.replace("Z", "+00:00")
        return datetime.fromisoformat(normalized)
    return None


def _env_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(value: str | None, default: int, minimum: int) -> int:
    if value is None or value == "":
        return default
    parsed = int(value)
    if parsed < minimum:
        raise ValueError(f"expected integer >= {minimum}, got {parsed}")
    return parsed


def _env_optional_int(value: str | None) -> int | None:
    if value is None or value == "":
        return 9108
    if value.strip().lower() in {"off", "none", "disabled"}:
        return None
    return int(value)


def _env_float(value: str | None, default: float, minimum: float) -> float:
    if value is None or value == "":
        return default
    parsed = float(value)
    if parsed < minimum:
        raise ValueError(f"expected float >= {minimum}, got {parsed}")
    return parsed


if __name__ == "__main__":
    raise SystemExit(main())

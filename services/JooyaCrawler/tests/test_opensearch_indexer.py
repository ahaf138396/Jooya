import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from services.opensearch_indexer import (  # noqa: E402
    DeadLetterRecord,
    IndexerConfig,
    JsonlQueueConsumer,
    OpenSearchIndexerService,
    QueueMessage,
    build_bulk_upsert_body,
    deterministic_document_id,
)


class FakeQueue:
    def __init__(self, messages):
        self.messages = list(messages)
        self.acked = []
        self.nacked = []
        self.dead_letters = []

    def receive(self, max_messages, wait_seconds):
        batch = self.messages[:max_messages]
        self.messages = self.messages[max_messages:]
        return batch

    def ack(self, messages):
        self.acked.extend(messages)

    def nack(self, messages, reason):
        self.nacked.append((list(messages), reason))

    def dead_letter(self, records):
        self.dead_letters.extend(records)

    def lag(self):
        return float(len(self.messages))


class FakeOpenSearchClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def bulk(self, body, request_timeout):
        self.calls.append({"body": body, "request_timeout": request_timeout})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class TransientSearchError(Exception):
    status_code = 503


@pytest.fixture
def config():
    return IndexerConfig(
        index_name="jooya-test",
        batch_size=10,
        max_attempts=3,
        initial_backoff_seconds=0.01,
        max_backoff_seconds=0.05,
        metrics_port=None,
    )


def test_deterministic_document_id_prefers_explicit_id_and_hashes_urls():
    assert deterministic_document_id({"document_id": "doc-1", "url": "https://example.com/a"}) == "doc-1"

    first = deterministic_document_id({"url": "HTTPS://Example.com/A"})
    second = deterministic_document_id({"url": "https://example.com/a"})

    assert first == second
    assert first.startswith("url:")


def test_bulk_body_uses_update_with_doc_as_upsert():
    body = build_bulk_upsert_body("jooya-test", [("doc-1", {"url": "https://example.com", "title": "Hello"})])
    lines = [json.loads(line) for line in body.strip().splitlines()]

    assert lines == [
        {"update": {"_index": "jooya-test", "_id": "doc-1"}},
        {"doc": {"url": "https://example.com", "title": "Hello"}, "doc_as_upsert": True},
    ]


def test_run_once_bulk_indexes_and_acks_successful_batch(config):
    message = QueueMessage(payload={"document": {"id": "doc-1", "url": "https://example.com"}}, message_id="msg-1")
    queue = FakeQueue([message])
    client = FakeOpenSearchClient([
        {"errors": False, "items": [{"update": {"status": 200}}]},
    ])
    sleeps = []
    service = OpenSearchIndexerService(config, client, queue, sleep=sleeps.append)

    assert service.run_once() == 1

    assert queue.acked == [message]
    assert queue.dead_letters == []
    assert sleeps == []
    assert len(client.calls) == 1
    assert '"doc_as_upsert":true' in client.calls[0]["body"]


def test_transient_bulk_exception_retries_with_exponential_backoff(config):
    message = QueueMessage(payload={"id": "doc-1", "url": "https://example.com"}, message_id="msg-1")
    queue = FakeQueue([message])
    client = FakeOpenSearchClient([
        TransientSearchError("cluster unavailable"),
        {"errors": False, "items": [{"update": {"status": 200}}]},
    ])
    sleeps = []
    service = OpenSearchIndexerService(config, client, queue, sleep=sleeps.append)

    service.run_once()

    assert len(client.calls) == 2
    assert sleeps == [0.01]
    assert queue.acked == [message]
    assert queue.dead_letters == []


def test_bulk_item_failures_retry_transient_items_and_dead_letter_permanent_items(config):
    ok_message = QueueMessage(payload={"id": "ok", "url": "https://example.com/ok"}, message_id="ok-msg")
    retry_message = QueueMessage(payload={"id": "retry", "url": "https://example.com/retry"}, message_id="retry-msg")
    bad_message = QueueMessage(payload={"id": "bad", "url": "https://example.com/bad"}, message_id="bad-msg")
    queue = FakeQueue([ok_message, retry_message, bad_message])
    client = FakeOpenSearchClient([
        {
            "errors": True,
            "items": [
                {"update": {"status": 200}},
                {"update": {"status": 503, "error": {"type": "unavailable"}}},
                {"update": {"status": 400, "error": {"type": "mapper_parsing_exception"}}},
            ],
        },
        {"errors": False, "items": [{"update": {"status": 200}}]},
    ])
    sleeps = []
    service = OpenSearchIndexerService(config, client, queue, sleep=sleeps.append)

    service.run_once()

    assert queue.acked == [ok_message, retry_message]
    assert [record.message for record in queue.dead_letters] == [bad_message]
    assert queue.dead_letters[0].reason == "mapper_parsing_exception"
    assert sleeps == [0.01]
    assert len(client.calls) == 2
    second_bulk_lines = [json.loads(line) for line in client.calls[1]["body"].strip().splitlines()]
    assert second_bulk_lines[0]["update"]["_id"] == "retry"


def test_invalid_document_goes_to_dead_letter_without_bulk_call(config):
    message = QueueMessage(payload={"document": []}, message_id="msg-1")
    queue = FakeQueue([message])
    client = FakeOpenSearchClient([])
    service = OpenSearchIndexerService(config, client, queue, sleep=lambda _delay: None)

    service.run_once()

    assert client.calls == []
    assert queue.acked == []
    assert len(queue.dead_letters) == 1
    assert queue.dead_letters[0].reason == "invalid_document"
    assert queue.dead_letters[0].retryable is False


def test_jsonl_queue_consumer_reads_events_and_writes_dead_letters(tmp_path):
    source = tmp_path / "queue.jsonl"
    dlq = tmp_path / "dlq.jsonl"
    source.write_text(
        '\n'.join([
            json.dumps({"message_id": "msg-1", "document": {"id": "doc-1"}}),
            "not-json",
        ])
        + "\n",
        encoding="utf-8",
    )
    consumer = JsonlQueueConsumer(str(source), str(dlq))

    messages = consumer.receive(10, 0)
    consumer.dead_letter([DeadLetterRecord(messages[0], "manual_failure", "boom", retryable=False)])

    assert len(messages) == 1
    assert messages[0].message_id == "msg-1"
    dlq_records = [json.loads(line) for line in dlq.read_text(encoding="utf-8").splitlines()]
    assert [record["reason"] for record in dlq_records] == ["invalid_json", "manual_failure"]

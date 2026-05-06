import asyncio

import pytest
from loguru import logger

from crawler.storage.radar_queue_manager import FrontierTask
from crawler.worker import Worker


class OneShotQueue:
    def __init__(self, task: FrontierTask):
        self._task = task
        self._done = False

    async def count_scheduled(self):
        return 0

    async def dequeue_task(self):
        if self._done:
            await asyncio.sleep(0.01)
            return None
        self._done = True
        return self._task


@pytest.mark.anyio
async def test_correlation_id_propagates_from_frontier_to_worker_structured_log(monkeypatch):
    task = FrontierTask(
        id=10,
        url="https://example.com/page",
        source_id=3,
        depth=0,
        priority=100,
        task_kind="PAGE",
        correlation_id="9d6de0f7-e4a0-4bf8-a70d-7fd8f04cbef7",
    )
    queue = OneShotQueue(task)
    worker = Worker(queue=queue, mongo=None, worker_id=17)

    records = []
    sink_id = logger.add(lambda m: records.append(m.record), serialize=False)

    async def _stop_after_first(_task):
        raise asyncio.CancelledError()

    monkeypatch.setattr(worker, "process_url", _stop_after_first)

    with pytest.raises(asyncio.CancelledError):
        await worker.run()

    logger.remove(sink_id)

    matching = [
        r
        for r in records
        if r.get("message") == "Task dequeued"
        and r.get("extra", {}).get("correlation_id") == task.correlation_id
    ]
    assert matching, "expected structured dequeue log to include correlation_id"

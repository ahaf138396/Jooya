import pytest

from crawler.storage.radar_queue_manager import (
    FrontierTask,
    RadarQueueManager,
    STATUS_DONE,
    STATUS_SCHEDULED,
)

@pytest.fixture(autouse=True)
def set_radar_database_url(monkeypatch):
    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")

class RecordingConnection:
    def __init__(self, *, fetchrow_result=None, fetchval_result=0):
        default_preflight_row = {
            "has_urls_frontier": True,
            "has_frontier_url_sources": True,
            "has_global_frontier_key": True,
            "has_frontier_insert_defaults": True,
            "has_sources": True,
            "has_frontierstatus_enum": True,
            "has_taskkind_enum": True,
            "has_errorcategory_enum": True,
        }
        self.fetchrow_result = fetchrow_result if fetchrow_result is not None else default_preflight_row
        self.fetchval_result = fetchval_result
        self.executed = []
        self.fetchval_calls = []
        self.fetchrow_calls = []

    async def execute(self, query, *args):
        self.executed.append((query.strip(), args))

    async def fetchval(self, *args):
        self.fetchval_calls.append(args)
        return self.fetchval_result

    async def fetchrow(self, *args):
        self.fetchrow_calls.append(args)
        if isinstance(self.fetchrow_result, list):
            if not self.fetchrow_result:
                return None
            return self.fetchrow_result.pop(0)
        return self.fetchrow_result

class AsyncpgConnectionDouble(RecordingConnection):
    """Behaves like asyncpg connection while bypassing RecordingConnection shortcut."""

class AcquireContext:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        return self.connection

    async def __aexit__(self, exc_type, exc, tb):
        return False

class DummyPool:
    def __init__(self, connection):
        self.connection = connection
        self.closed = False

    def acquire(self):
        return AcquireContext(self.connection)

    async def close(self):
        self.closed = True

@pytest.mark.anyio
async def test_connect_normalizes_radar_url(monkeypatch):
    created = {}

    async def fake_create_pool(dsn, min_size, max_size):
        created["dsn"] = dsn
        created["min_size"] = min_size
        created["max_size"] = max_size
        return DummyPool(RecordingConnection())

    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql+psycopg2://user:pw@host:5432/db")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()
    await manager.connect()

    assert created["dsn"] == "postgresql://user:pw@host:5432/db"
    assert created["min_size"] == 1
    assert created["max_size"] == 10

@pytest.mark.anyio
async def test_connect_uses_pool_size_from_environment(monkeypatch):
    created = {}

    async def fake_create_pool(dsn, min_size, max_size):
        created["dsn"] = dsn
        created["min_size"] = min_size
        created["max_size"] = max_size
        return DummyPool(RecordingConnection())

    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")
    monkeypatch.setenv("QUEUE_POOL_MIN_SIZE", "2")
    monkeypatch.setenv("QUEUE_POOL_MAX_SIZE", "12")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()
    await manager.connect()

    assert created["dsn"] == "postgresql://user:pw@host:5432/db"
    assert created["min_size"] == 2
    assert created["max_size"] == 12

@pytest.mark.anyio
async def test_connect_aligns_pool_max_size_when_smaller_than_min(monkeypatch):
    created = {}

    async def fake_create_pool(dsn, min_size, max_size):
        created["min_size"] = min_size
        created["max_size"] = max_size
        return DummyPool(RecordingConnection())

    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")
    monkeypatch.setenv("QUEUE_POOL_MIN_SIZE", "8")
    monkeypatch.setenv("QUEUE_POOL_MAX_SIZE", "3")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()
    await manager.connect()

    assert created["min_size"] == 8
    assert created["max_size"] == 8
    assert isinstance(manager.pool, DummyPool)

@pytest.mark.anyio
async def test_connect_fails_when_frontier_table_missing_after_preflight_retries(monkeypatch):
    async def fake_create_pool(dsn, min_size, max_size):
        _ = (dsn, min_size, max_size)
        missing_frontier = {
            "has_urls_frontier": False,
            "has_frontier_url_sources": True,
            "has_global_frontier_key": True,
            "has_frontier_insert_defaults": True,
            "has_sources": True,
            "has_frontierstatus_enum": True,
            "has_taskkind_enum": True,
            "has_errorcategory_enum": True,
        }
        return DummyPool(RecordingConnection(fetchrow_result=[missing_frontier, missing_frontier]))

    async def fake_sleep(_seconds):
        return None

    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")
    monkeypatch.setenv("QUEUE_SCHEMA_PREFLIGHT_RETRIES", "2")
    monkeypatch.setenv("QUEUE_SCHEMA_PREFLIGHT_BACKOFF_BASE_SECONDS", "0")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )
    monkeypatch.setattr("crawler.storage.radar_queue_manager.asyncio.sleep", fake_sleep)

    manager = RadarQueueManager()

    with pytest.raises(RuntimeError, match="public.urls_frontier"):
        await manager.connect()

    assert manager.pool is None


@pytest.mark.anyio
async def test_connect_fails_fast_when_frontier_source_link_table_is_missing(monkeypatch):
    async def fake_create_pool(dsn, min_size, max_size):
        _ = (dsn, min_size, max_size)
        missing_links = {
            "has_urls_frontier": True,
            "has_frontier_url_sources": False,
            "has_global_frontier_key": True,
            "has_frontier_insert_defaults": True,
            "has_sources": True,
            "has_frontierstatus_enum": True,
            "has_taskkind_enum": True,
            "has_errorcategory_enum": True,
        }
        return DummyPool(RecordingConnection(fetchrow_result=missing_links))

    monkeypatch.setenv("QUEUE_SCHEMA_PREFLIGHT_RETRIES", "1")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()
    with pytest.raises(RuntimeError, match="public.frontier_url_sources"):
        await manager.connect()

    assert manager.pool is None

@pytest.mark.anyio
async def test_connect_fails_fast_when_global_frontier_key_is_missing(monkeypatch):
    preflight_row = {
        "has_urls_frontier": True,
        "has_frontier_url_sources": True,
        "has_global_frontier_key": False,
        "has_frontier_insert_defaults": True,
        "has_sources": True,
        "has_frontierstatus_enum": True,
        "has_taskkind_enum": True,
        "has_errorcategory_enum": True,
    }

    async def fake_create_pool(dsn, min_size, max_size):
        _ = (dsn, min_size, max_size)
        return DummyPool(RecordingConnection(fetchrow_result=preflight_row))

    monkeypatch.setenv("QUEUE_SCHEMA_PREFLIGHT_RETRIES", "1")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()
    with pytest.raises(RuntimeError, match="uq_frontier_url_task_kind"):
        await manager.connect()


@pytest.mark.anyio
async def test_connect_fails_fast_when_frontier_insert_defaults_are_missing(monkeypatch):
    preflight_row = {
        "has_urls_frontier": True,
        "has_frontier_url_sources": True,
        "has_global_frontier_key": True,
        "has_frontier_insert_defaults": False,
        "has_sources": True,
        "has_frontierstatus_enum": True,
        "has_taskkind_enum": True,
        "has_errorcategory_enum": True,
    }

    async def fake_create_pool(dsn, min_size, max_size):
        _ = (dsn, min_size, max_size)
        return DummyPool(RecordingConnection(fetchrow_result=preflight_row))

    monkeypatch.setenv("QUEUE_SCHEMA_PREFLIGHT_RETRIES", "1")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()
    with pytest.raises(RuntimeError, match="server defaults on urls_frontier"):
        await manager.connect()


@pytest.mark.anyio
async def test_connect_raises_after_cleanup_on_failure(monkeypatch):
    async def fake_create_pool(dsn, min_size, max_size):
        raise RuntimeError("boom")

    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")
    monkeypatch.setattr(
        "crawler.storage.radar_queue_manager.asyncpg.create_pool", fake_create_pool
    )

    manager = RadarQueueManager()

    with pytest.raises(RuntimeError, match="boom"):
        await manager.connect()

    assert manager.pool is None

@pytest.mark.anyio
async def test_enqueue_url_respects_max_depth(monkeypatch):
    manager = RadarQueueManager(max_depth=1)
    conn = RecordingConnection()
    manager.pool = DummyPool(conn)

    await manager.enqueue_url("https://example.com/depth2", source_id=1, depth=2, priority=0)

    assert conn.executed == []

@pytest.mark.anyio
async def test_enqueue_url_persists_when_depth_allowed():
    manager = RadarQueueManager(max_depth=None)
    conn = RecordingConnection()
    manager.pool = DummyPool(conn)

    await manager.enqueue_url(
        "https://example.com/page",
        source_id=42,
        depth=0,
        priority=5,
    )

    assert len(conn.executed) == 1
    _, args = conn.executed[0]
    assert args == (
        "https://example.com/page",
        42,
        0,
        5,
        STATUS_SCHEDULED,
    )

@pytest.mark.anyio
async def test_enqueue_url_conflict_without_force_recrawl_does_not_reschedule(monkeypatch):
    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")
    manager = RadarQueueManager(max_depth=None)
    conn = AsyncpgConnectionDouble()
    manager.pool = DummyPool(conn)

    await manager.enqueue_url(
        "https://example.com/retry",
        source_id=7,
        depth=1,
        priority=2,
        force_recrawl=False,
    )

    assert len(conn.executed) == 1
    query, args = conn.executed[0]
    assert "ON CONFLICT (url, task_kind)" in query
    assert "status = $5" not in query
    assert "fail_count = 0" not in query
    assert "WHERE urls_frontier.status IN ($8, $9)" in query
    assert "INSERT INTO frontier_url_sources" in query
    assert "ON CONFLICT (frontier_id, source_id)" in query
    assert args[7] == "FAILED"
    assert args[8] == STATUS_SCHEDULED

@pytest.mark.anyio
async def test_enqueue_url_conflict_with_force_recrawl_forces_reschedule(monkeypatch):
    monkeypatch.setenv("RADAR_DATABASE_URL", "postgresql://user:pw@host:5432/db")
    manager = RadarQueueManager(max_depth=None)
    conn = AsyncpgConnectionDouble()
    manager.pool = DummyPool(conn)

    await manager.enqueue_url(
        "https://example.com/retry",
        source_id=7,
        depth=1,
        priority=2,
        force_recrawl=True,
    )

    assert len(conn.executed) == 1
    query, args = conn.executed[0]
    assert "ON CONFLICT (url, task_kind)" in query
    assert "status = $5" in query
    assert "scheduled_for = COALESCE(EXCLUDED.scheduled_for, NOW())" in query
    assert "fail_count = 0" in query
    assert "last_error_code = NULL" in query
    assert "WHERE urls_frontier.status IS DISTINCT FROM $5" in query
    assert "INSERT INTO frontier_url_sources" in query
    assert "ON CONFLICT (frontier_id, source_id)" in query
    assert args[4] == STATUS_SCHEDULED

@pytest.mark.anyio
async def test_dequeue_task_returns_frontier_task():
    manager = RadarQueueManager(max_depth=None)
    row = {
        "id": 10,
        "url": "https://example.com",
        "source_id": 1,
        "depth": 0,
        "priority": 3,
    }
    conn = RecordingConnection(fetchrow_result=row)
    manager.pool = DummyPool(conn)

    task = await manager.dequeue_task()

    assert isinstance(task, FrontierTask)
    assert task.id == 10
    assert task.url == row["url"]
    assert task.priority == row["priority"]
    assert conn.fetchrow_calls  # ensures query executed

@pytest.mark.anyio
async def test_count_scheduled_without_pool_is_zero():
    manager = RadarQueueManager(max_depth=None)
    manager.pool = None

    count = await manager.count_scheduled()
    assert count == 0

@pytest.mark.anyio
async def test_mark_done_and_failed_execute_statements():
    manager = RadarQueueManager(max_depth=None)
    conn = RecordingConnection()
    manager.pool = DummyPool(conn)

    await manager.mark_done(5, 200)
    await manager.mark_failed(7, status_code=500, error_code="TIMEOUT", error_category="network")

    assert len(conn.executed) == 2
    first_query, first_args = conn.executed[0]
    assert "UPDATE urls_frontier" in first_query
    assert first_args[0] == STATUS_DONE

    second_query, second_args = conn.executed[1]
    assert "fail_count" in second_query
    assert "scheduled_for" in second_query
    assert second_args[0] == STATUS_SCHEDULED
    assert second_args[1] == 300
    assert second_args[2] == 500
    assert second_args[3] == "TIMEOUT"
    assert second_args[4] == "NETWORK"
    assert second_args[5] == 7

@pytest.mark.anyio
async def test_reschedule_normalizes_error_category_for_sql():
    manager = RadarQueueManager(max_depth=None)
    conn = RecordingConnection(fetchrow_result={"scheduled_for": None, "fail_count": 1, "last_error_code": "TIMEOUT", "error_category": "NETWORK"})
    manager.pool = DummyPool(conn)

    await manager.reschedule(9, status_code=500, error_code="TIMEOUT", error_category="network")

    assert len(conn.fetchrow_calls) == 1
    call = conn.fetchrow_calls[0]
    assert call[6] == "NETWORK"

@pytest.mark.anyio
async def test_mark_done_increments_crawled_count_when_limited():
    manager = RadarQueueManager(max_depth=None, max_pages=2)
    manager.crawled_count = 1
    conn = RecordingConnection()
    manager.pool = DummyPool(conn)

    await manager.mark_done(5, 200)

    assert manager.crawled_count == 2

@pytest.mark.anyio
async def test_enqueue_respects_max_pages(monkeypatch):
    manager = RadarQueueManager(max_depth=None, max_pages=1)
    manager.crawled_count = 1
    conn = RecordingConnection()
    manager.pool = DummyPool(conn)

    await manager.enqueue_url(
        "https://example.com/page",
        source_id=1,
        depth=0,
        priority=0,
    )

    assert conn.executed == []
    assert manager.has_reached_max_pages()

@pytest.mark.anyio
async def test_mark_terminal_failed_normalizes_error_category_for_sql():
    manager = RadarQueueManager(max_depth=None)
    conn = RecordingConnection()
    manager.pool = DummyPool(conn)

    await manager.mark_terminal_failed(11, status_code=503, error_code="TIMEOUT", error_category="network")

    assert len(conn.executed) == 1
    query, args = conn.executed[0]
    assert "status=$1" in query
    assert "scheduled_for=NOW()" in query
    assert args[0] == "FAILED"
    assert args[1] == 503
    assert args[2] == "TIMEOUT"
    assert args[3] == "NETWORK"
    assert args[4] == 11

from datetime import datetime, timezone
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from radar.domain.models import FrontierStatus, TaskKind
from radar.infra.repositories.frontier_repo import FrontierRepository


def _compile(stmt) -> str:
    return str(
        stmt.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )


def test_upsert_conflict_normal_path_has_status_guard():
    session = MagicMock()
    repo = FrontierRepository(session)
    captured = []

    def _execute(stmt):
        captured.append(stmt)
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        return result

    repo.session.execute.side_effect = _execute

    repo.upsert_frontier_entries(
        [
            {
                "url": "https://example.com/a",
                "source_id": 1,
                "task_kind": TaskKind.PAGE,
                "depth": 0,
                "priority": 1,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": datetime.now(timezone.utc),
                "force_recrawl": False,
            }
        ]
    )

    assert repo.session.execute.call_count == 1
    sql = _compile(captured[0])

    assert "ON CONFLICT (url, source_id, task_kind) DO UPDATE" in sql
    assert "WHERE urls_frontier.status IN" in sql
    update_segment = sql.split("DO UPDATE SET", 1)[1]
    assert "fail_count =" not in update_segment


def test_upsert_conflict_force_recrawl_resets_error_fields():
    session = MagicMock()
    repo = FrontierRepository(session)
    captured = []

    def _execute(stmt):
        captured.append(stmt)
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        return result

    repo.session.execute.side_effect = _execute

    repo.upsert_frontier_entries(
        [
            {
                "url": "https://example.com/b",
                "source_id": 1,
                "task_kind": TaskKind.PAGE,
                "depth": 0,
                "priority": 1,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": datetime.now(timezone.utc),
                "force_recrawl": True,
            }
        ]
    )

    assert repo.session.execute.call_count == 1
    sql = _compile(captured[0])

    assert "ON CONFLICT (url, source_id, task_kind) DO UPDATE" in sql
    assert "WHERE urls_frontier.status IN" not in sql
    update_segment = sql.split("DO UPDATE SET", 1)[1]
    assert "status = 'SCHEDULED'" in update_segment
    assert "fail_count = 0" in update_segment
    assert "last_http_status = NULL" in update_segment
    assert "last_error_code = NULL" in update_segment
    assert "error_category = NULL" in update_segment


def test_upsert_frontier_entries_bulk_mixed_executes_once_per_group():
    session = MagicMock()
    repo = FrontierRepository(session)
    captured = []

    def _execute(stmt):
        captured.append(stmt)
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        return result

    repo.session.execute.side_effect = _execute

    repo.upsert_frontier_entries(
        [
            {
                "url": "https://example.com/normal-1",
                "source_id": 1,
                "task_kind": TaskKind.PAGE,
                "depth": 0,
                "priority": 1,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": datetime.now(timezone.utc),
                "force_recrawl": False,
            },
            {
                "url": "https://example.com/normal-2",
                "source_id": 1,
                "task_kind": TaskKind.PAGE,
                "depth": 0,
                "priority": 2,
                "status": FrontierStatus.PENDING,
                "scheduled_for": datetime.now(timezone.utc),
                "force_recrawl": False,
            },
            {
                "url": "https://example.com/force-1",
                "source_id": 1,
                "task_kind": TaskKind.PAGE,
                "depth": 0,
                "priority": 3,
                "status": FrontierStatus.SCHEDULED,
                "scheduled_for": datetime.now(timezone.utc),
                "force_recrawl": True,
            },
        ]
    )

    assert repo.session.execute.call_count == 2
    normal_sql = _compile(captured[0])
    force_sql = _compile(captured[1])

    assert normal_sql.count("), (") == 1
    assert "WHERE urls_frontier.status IN" in normal_sql
    assert "status = excluded.status" in normal_sql

    assert force_sql.count("), (") == 0
    assert "WHERE urls_frontier.status IN" not in force_sql
    assert "status = 'SCHEDULED'" in force_sql
    assert "fail_count" in force_sql

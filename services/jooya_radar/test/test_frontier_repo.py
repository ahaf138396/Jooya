from datetime import datetime, timezone
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

from radar.domain.models import FrontierStatus, TaskKind
from radar.infra.repositories.frontier_repo import FrontierRepository


def _extract_upsert_sql(repo: FrontierRepository, **kwargs) -> str:
    captured = {}

    def _execute(stmt):
        captured["stmt"] = stmt
        result = MagicMock()
        result.scalar_one.return_value = object()
        return result

    repo.session.execute.side_effect = _execute

    repo.upsert_frontier_entry(
        url="https://example.com/item",
        source_id=1,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=1,
        status=FrontierStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc),
        **kwargs,
    )

    return str(
        captured["stmt"].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )


def test_upsert_conflict_normal_path_has_status_guard():
    session = MagicMock()
    repo = FrontierRepository(session)

    sql = _extract_upsert_sql(repo, force_recrawl=False)

    assert "ON CONFLICT (url, source_id, task_kind) DO UPDATE" in sql
    assert "WHERE urls_frontier.status IN" in sql
    update_segment = sql.split("DO UPDATE SET", 1)[1]
    assert "fail_count =" not in update_segment


def test_upsert_conflict_force_recrawl_resets_error_fields():
    session = MagicMock()
    repo = FrontierRepository(session)

    sql = _extract_upsert_sql(repo, force_recrawl=True)

    assert "ON CONFLICT (url, source_id, task_kind) DO UPDATE" in sql
    assert "WHERE urls_frontier.status IN" not in sql
    assert "status = %(param" in sql
    update_segment = sql.split("DO UPDATE SET", 1)[1]
    assert "fail_count = %(param" in update_segment
    assert "last_http_status = %(param" in update_segment
    assert "last_error_code = %(param" in update_segment
    assert "error_category = %(param" in update_segment

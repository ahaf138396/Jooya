from radar.domain.models import FrontierUrlSource, UrlFrontier


def test_frontier_url_sources_is_registered_in_radar_schema():
    table = FrontierUrlSource.__table__

    assert set(table.columns.keys()) == {"frontier_id", "source_id", "discovered_at"}
    assert list(table.primary_key.columns.keys()) == ["frontier_id", "source_id"]
    assert {foreign_key.target_fullname for foreign_key in table.foreign_keys} == {
        "urls_frontier.id",
        "sources.id",
    }


def test_frontier_schema_has_global_dedupe_key_and_server_defaults():
    table = UrlFrontier.__table__

    assert any(
        constraint.name == "uq_frontier_url_task_kind"
        and [column.name for column in constraint.columns] == ["url", "task_kind"]
        for constraint in table.constraints
    )
    assert table.c.fail_count.server_default is not None
    assert table.c.created_at.server_default is not None
    assert table.c.updated_at.server_default is not None

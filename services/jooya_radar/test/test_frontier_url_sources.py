from radar.domain.models import FrontierUrlSource


def test_frontier_url_sources_is_registered_in_radar_schema():
    table = FrontierUrlSource.__table__

    assert set(table.columns.keys()) == {"frontier_id", "source_id", "discovered_at"}
    assert list(table.primary_key.columns.keys()) == ["frontier_id", "source_id"]
    assert {foreign_key.target_fullname for foreign_key in table.foreign_keys} == {
        "urls_frontier.id",
        "sources.id",
    }

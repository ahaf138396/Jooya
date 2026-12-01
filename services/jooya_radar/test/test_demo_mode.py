import json

import pytest

from radar.api.routes import analysis_runs
from radar.api.routes.analysis_runs import AnalysisRunRead
from radar.domain.services import analysis_service


def test_demo_endpoint_returns_real_snapshot_without_network(monkeypatch):
    def network_must_not_run(*_args, **_kwargs):
        pytest.fail("Demo Mode must not contact the original website.")

    monkeypatch.setattr(analysis_service, "fetch_page", network_must_not_run)
    monkeypatch.setattr(analysis_service, "validate_public_destination", network_must_not_run)

    source = json.loads(analysis_service.DEMO_RUN_PATH.read_text(encoding="utf-8"))
    demo = analysis_runs.get_demo_analysis_run()
    validated = AnalysisRunRead.model_validate(demo)

    assert source["mode"] == "LIVE"
    assert source["status"] in {"COMPLETED", "PARTIAL"}
    assert source["successful_count"] >= 1
    assert source["completed_at"]
    assert demo["id"] == source["id"]
    assert demo["mode"] == "DEMO"
    assert demo["normalized_url"] == source["normalized_url"]
    assert demo["result_snapshot"] == source["result_snapshot"]
    assert demo["successful_count"] == len(
        [page for page in demo["result_snapshot"]["pages"] if page["status"] == "COMPLETED"]
    )
    assert demo["result_snapshot"]["scores"]["overall"] is not None
    assert validated.mode == "DEMO"


def test_demo_mode_rejects_non_live_or_unscored_source(monkeypatch, tmp_path):
    invalid = {
        "mode": "DEMO",
        "status": "COMPLETED",
        "successful_count": 0,
        "result_snapshot": {"pages": [], "scores": {}},
    }
    demo_path = tmp_path / "demo.json"
    demo_path.write_text(json.dumps(invalid), encoding="utf-8")
    monkeypatch.setattr(analysis_service, "DEMO_RUN_PATH", demo_path)

    with pytest.raises(ValueError, match="completed LIVE"):
        analysis_service.load_demo_run()

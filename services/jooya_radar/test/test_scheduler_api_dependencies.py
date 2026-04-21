from fastapi.testclient import TestClient

from radar.api.deps import get_db
from radar.config import Settings
from radar.domain.services.scheduler_service import SchedulerService
from radar.main import create_app


class _TrackingClient:
    created = 0
    closed = 0

    def __init__(self, **kwargs):
        type(self).created += 1
        self.kwargs = kwargs

    def close(self):
        type(self).closed += 1


def test_scheduler_routes_keep_behavior_with_generator_discovery_dependency(monkeypatch):
    from radar.api import deps

    _TrackingClient.created = 0
    _TrackingClient.closed = 0

    monkeypatch.setattr(deps.httpx, "Client", _TrackingClient)
    monkeypatch.setattr(
        SchedulerService,
        "run_scheduler_iteration",
        lambda self, *args, **kwargs: {"sources": 1, "scheduled": 1},
    )
    monkeypatch.setattr(SchedulerService, "force_recrawl", lambda self, *args, **kwargs: 2)
    monkeypatch.setattr(SchedulerService, "schedule_seeds_for_source", lambda self, *args, **kwargs: 3)

    app = create_app(Settings())
    app.dependency_overrides[get_db] = lambda: object()
    client = TestClient(app)

    run_once = client.post("/api/radar/v1/scheduler/run-once")
    force_recrawl = client.post("/api/radar/v1/scheduler/source/12/force-recrawl")
    refresh_seeds = client.post("/api/radar/v1/discovery/12/seed/refresh")
    reschedule_seeds = client.post("/api/radar/v1/sources/12/reschedule-seeds")

    assert run_once.status_code == 200
    assert run_once.json()["scheduled"] == 1

    assert force_recrawl.status_code == 200
    assert force_recrawl.json() == {"count": 2, "source_id": 12, "operation": "force_recrawl", "status": "ok"}

    assert refresh_seeds.status_code == 200
    assert refresh_seeds.json() == {"count": 3, "source_id": 12, "operation": "refresh_seed", "status": "ok"}

    assert reschedule_seeds.status_code == 200
    assert reschedule_seeds.json() == {"count": 3, "source_id": 12, "operation": "reschedule_seeds", "status": "ok"}

    assert _TrackingClient.created == 4
    assert _TrackingClient.closed == 4

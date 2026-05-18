from fastapi.testclient import TestClient

from radar.api.deps import get_db, get_scheduler_service
from radar.config import Settings
from radar.domain.services.scheduler_service import SchedulerService
from radar.main import create_app
from radar.api.auth.tokens import issue_token_pair


class _TrackingClient:
    created = 0
    closed = 0

    def __init__(self, **kwargs):
        type(self).created += 1
        self.kwargs = kwargs

    def close(self):
        type(self).closed += 1


class _FakeSession:
    def in_transaction(self):
        return False

    def begin(self):
        class _BeginContext:
            def __enter__(self):
                return None

            def __exit__(self, exc_type, exc, tb):
                return False

        return _BeginContext()


def _auth_headers() -> dict[str, str]:
    access_token, _, _ = issue_token_pair(user_id="tester", role="admin")
    return {"Authorization": f"Bearer {access_token}"}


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
    app.dependency_overrides[get_db] = lambda: _FakeSession()
    client = TestClient(app)

    headers = _auth_headers()
    run_once = client.post("/api/radar/v1/scheduler/run-once", headers=headers)
    force_recrawl = client.post("/api/radar/v1/scheduler/source/12/force-recrawl", headers=headers)
    refresh_seeds = client.post("/api/radar/v1/discovery/12/seed/refresh", headers=headers)
    reschedule_seeds = client.post("/api/radar/v1/sources/12/reschedule-seeds", headers=headers)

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


class _TrackingUnitOfWork:
    entered = 0
    exited = 0
    active = False

    def transactional(self):
        class _TxContext:
            def __enter__(ctx_self):
                _TrackingUnitOfWork.entered += 1
                _TrackingUnitOfWork.active = True

            def __exit__(ctx_self, exc_type, exc, tb):
                _TrackingUnitOfWork.active = False
                _TrackingUnitOfWork.exited += 1

        return _TxContext()


class _SchedulerWithUoW:
    def __init__(self):
        self.unit_of_work = _TrackingUnitOfWork()
        self.max_global_per_run = 100
        self.schedule_calls: list[dict] = []

    def schedule_seeds_for_source(self, source_id: int, **kwargs) -> int:
        self.schedule_calls.append(
            {
                "source_id": source_id,
                "inside_uow": _TrackingUnitOfWork.active,
                "kwargs": kwargs,
            }
        )
        return 4


def test_refresh_and_reschedule_seeds_run_inside_unit_of_work():
    _TrackingUnitOfWork.entered = 0
    _TrackingUnitOfWork.exited = 0
    _TrackingUnitOfWork.active = False

    scheduler = _SchedulerWithUoW()
    app = create_app(Settings())
    app.dependency_overrides[get_db] = lambda: object()
    app.dependency_overrides[get_scheduler_service] = lambda: scheduler
    client = TestClient(app)

    headers = _auth_headers()
    refresh_seeds = client.post("/api/radar/v1/discovery/12/seed/refresh", headers=headers)
    reschedule_seeds = client.post("/api/radar/v1/sources/12/reschedule-seeds", headers=headers)

    assert refresh_seeds.status_code == 200
    assert refresh_seeds.json() == {"count": 4, "source_id": 12, "operation": "refresh_seed", "status": "ok"}

    assert reschedule_seeds.status_code == 200
    assert reschedule_seeds.json() == {"count": 4, "source_id": 12, "operation": "reschedule_seeds", "status": "ok"}

    assert _TrackingUnitOfWork.entered == 2
    assert _TrackingUnitOfWork.exited == 2
    assert len(scheduler.schedule_calls) == 2
    assert all(call["inside_uow"] for call in scheduler.schedule_calls)

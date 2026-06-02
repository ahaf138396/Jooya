from fastapi.testclient import TestClient

from radar.api.deps import get_db, get_scheduler_service, require_authenticated_api_user, require_authenticated_user
from radar.config import Settings
from radar.domain.services.scheduler_service import SourceNotFoundError
from radar.main import create_app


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


def _make_client_with_scheduler(scheduler):
    app = create_app(Settings())
    app.dependency_overrides[get_db] = lambda: _FakeSession()
    app.dependency_overrides[get_scheduler_service] = lambda: scheduler
    admin_user = {"sub": "1", "role": "admin"}
    app.dependency_overrides[require_authenticated_api_user] = lambda: admin_user
    app.dependency_overrides[require_authenticated_user] = lambda: admin_user
    return TestClient(app)


def test_force_recrawl_returns_404_for_missing_source():
    class _MissingSourceScheduler:
        def force_recrawl(self, source_id: int, now, **kwargs):
            raise SourceNotFoundError(f"Source not found: {source_id}")

    client = _make_client_with_scheduler(_MissingSourceScheduler())
    response = client.post("/api/radar/v1/scheduler/source/321/force-recrawl")

    assert response.status_code == 404
    body = response.json()
    assert body["error_code"] == "SOURCE_NOT_FOUND"
    assert body["message"] == "Source not found."
    assert body["detail"] == {"source_id": 321}
    assert isinstance(body["trace_id"], str) and body["trace_id"]


def test_force_recrawl_returns_success_for_existing_source_with_candidates():
    class _ExistingSourceScheduler:
        def force_recrawl(self, source_id: int, now, **kwargs):
            return 3

    client = _make_client_with_scheduler(_ExistingSourceScheduler())
    response = client.post("/api/radar/v1/scheduler/source/12/force-recrawl")

    assert response.status_code == 200
    assert response.json() == {"count": 3, "source_id": 12, "operation": "force_recrawl", "status": "ok"}


def test_force_recrawl_returns_success_with_zero_count_for_existing_source():
    class _NoCandidatesScheduler:
        def force_recrawl(self, source_id: int, now, **kwargs):
            return 0

    client = _make_client_with_scheduler(_NoCandidatesScheduler())
    response = client.post("/api/radar/v1/scheduler/source/77/force-recrawl")

    assert response.status_code == 200
    assert response.json() == {"count": 0, "source_id": 77, "operation": "force_recrawl", "status": "ok"}

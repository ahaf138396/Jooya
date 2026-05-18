from fastapi.testclient import TestClient

from radar.config import Settings
from radar.main import create_app


ADMIN_TOKEN = "super-secret-token"


def _client() -> TestClient:
    app = create_app(Settings(radar_admin_token=ADMIN_TOKEN))
    return TestClient(app)


def test_protected_route_requires_authorization_header():
    client = _client()

    response = client.get("/api/radar/v1/sources")

    assert response.status_code == 401
    assert response.json()["error_code"] in {"unauthorized", "http_401"}
    assert response.json()["message"] == "Unauthorized."


def test_protected_route_rejects_invalid_authorization_header():
    client = _client()

    response = client.get("/api/radar/v1/sources", headers={"Authorization": "Bearer invalid"})

    assert response.status_code == 401
    assert response.json()["error_code"] in {"unauthorized", "http_401"}


def test_health_root_and_openapi_are_exempt_from_admin_auth():
    client = _client()

    root_response = client.get("/")
    openapi_response = client.get("/contracts/api/v1/openapi.json")
    health_response = client.get("/api/radar/v1/healthz")

    assert root_response.status_code == 200
    assert openapi_response.status_code == 200
    assert health_response.status_code == 200

from fastapi.testclient import TestClient

from radar.config import Settings
from radar.main import create_app


ALLOWED_ORIGIN = "https://ui.example.com"


def test_cors_preflight_includes_expected_headers_for_allowed_origin():
    app = create_app(
        Settings(
            cors_allow_origins=ALLOWED_ORIGIN,
            cors_allow_credentials=True,
        )
    )
    client = TestClient(app)

    response = client.options(
        "/api/radar/v1/health",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "GET" in response.headers["access-control-allow-methods"]


def test_cors_simple_request_sets_allow_origin_for_allowed_origin():
    app = create_app(
        Settings(
            cors_allow_origins=ALLOWED_ORIGIN,
            cors_allow_credentials=True,
        )
    )
    client = TestClient(app)

    response = client.get("/", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert response.headers["access-control-allow-credentials"] == "true"

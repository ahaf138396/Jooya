import uuid

from fastapi import HTTPException
from fastapi import Request
from fastapi.testclient import TestClient

from radar.main import create_app


def test_trace_id_is_generated_and_attached_to_request_state():
    app = create_app()

    @app.get("/test/trace")
    def trace_endpoint(request: Request):
        return {"trace_id": request.state.trace_id}

    client = TestClient(app)
    response = client.get("/test/trace")

    assert response.status_code == 200
    trace_id = response.json()["trace_id"]
    assert str(uuid.UUID(trace_id)) == trace_id


def test_valid_x_trace_id_is_reused_in_error_response():
    app = create_app()

    @app.get("/test/not-found")
    def not_found_endpoint():
        raise HTTPException(status_code=404, detail="not found")

    client = TestClient(app)

    provided_trace_id = str(uuid.uuid4())
    response = client.get("/test/not-found", headers={"X-Trace-Id": provided_trace_id})

    assert response.status_code == 404
    assert response.json()["trace_id"] == provided_trace_id


def test_invalid_x_trace_id_falls_back_to_generated_id_in_error_response():
    app = create_app()

    @app.get("/test/not-found")
    def not_found_endpoint():
        raise HTTPException(status_code=404, detail="not found")

    client = TestClient(app)

    response = client.get("/test/not-found", headers={"X-Trace-Id": "invalid-trace-id"})

    assert response.status_code == 404
    trace_id = response.json()["trace_id"]
    assert str(uuid.UUID(trace_id)) == trace_id

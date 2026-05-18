import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from radar.config import Settings
from radar.domain.services.auth_service import hash_password
from radar.main import create_app


JWT_SECRET = "test-secret"
JWT_ISSUER = "jooya-test"
JWT_AUDIENCE = "jooya-radar-test"


class _FakeSession:
    def commit(self):
        return None


class _FakeTokensRepo:
    store: dict[str, str] = {}

    def __init__(self, _session):
        pass

    def store_hash(self, *, jti: str, user_id: int, token_hash: str, expires_at):
        self.store[jti] = token_hash

    def find_active_by_jti(self, jti: str):
        token_hash = self.store.get(jti)
        if not token_hash:
            return None
        return SimpleNamespace(jti=jti, token_hash=token_hash, user_id=1)

    def revoke(self, token):
        self.store.pop(token.jti, None)


class _FakeUsersRepo:
    def __init__(self, _session):
        pass

    def find_by_username(self, username: str):
        if username != "admin":
            return None
        return SimpleNamespace(id=1, username="admin", role=SimpleNamespace(value="admin"), password_hash=hash_password("correct-password"), must_change_password=False)


class _FakeAuditRepo:
    def __init__(self, _session):
        pass

    def log(self, **kwargs):
        return None


def _client() -> TestClient:
    _FakeTokensRepo.store = {}
    app = create_app(
        Settings(
            jwt_secret_key=JWT_SECRET,
            jwt_issuer=JWT_ISSUER,
            jwt_audience=JWT_AUDIENCE,
            jwt_access_ttl_minutes=1,
            jwt_refresh_ttl_days=7,
        )
    )

    from radar.api.deps import get_db
    from radar.api.routes import auth

    app.dependency_overrides[get_db] = lambda: _FakeSession()

    from radar.api.deps import get_scheduler_service

    class _Scheduler:
        def run_scheduler_iteration(self, *args, **kwargs):
            return {"sources": 0, "scheduled": 0}

    app.dependency_overrides[get_scheduler_service] = lambda: _Scheduler()
    auth.UsersRepository = _FakeUsersRepo
    auth.AuthRefreshTokensRepository = _FakeTokensRepo
    auth.AuthAuditRepository = _FakeAuditRepo
    return TestClient(app)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sign_claims(claims: dict) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    head = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    body = _b64url_encode(json.dumps(claims, separators=(",", ":")).encode())
    sig = hmac.new(JWT_SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64url_encode(sig)}"


def _error_contract_assertion(payload: dict):
    assert payload["error_code"]
    assert payload["message"]
    assert "detail" in payload
    assert payload["trace_id"]


def _login(client: TestClient, username: str = "admin", password: str = "correct-password") -> dict:
    response = client.post("/api/radar/v1/auth/login", json={"username": username, "password": password})
    return {"status": response.status_code, "json": response.json()}


def test_login_success_and_failure():
    client = _client()
    success = _login(client)
    assert success["status"] == 200
    failure = _login(client, password="wrong-password")
    assert failure["status"] == 401
    _error_contract_assertion(failure["json"])


def test_access_token_valid_expired_and_tampered():
    client = _client()
    tokens = _login(client)["json"]
    assert client.post("/api/radar/v1/scheduler/run-once", headers={"Authorization": f"Bearer {tokens['access_token']}"}).status_code == 200

    now = datetime.now(timezone.utc)
    expired_token = _sign_claims({"sub": "1", "role": "admin", "token_type": "access", "jti": "expired", "iss": JWT_ISSUER, "aud": JWT_AUDIENCE, "iat": int((now - timedelta(minutes=10)).timestamp()), "nbf": int((now - timedelta(minutes=10)).timestamp()), "exp": int((now - timedelta(minutes=1)).timestamp())})
    expired = client.get("/api/radar/v1/sources", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired.status_code == 401
    _error_contract_assertion(expired.json())

    tampered = tokens["access_token"][:-1] + ("A" if tokens["access_token"][-1] != "A" else "B")
    tampered_response = client.get("/api/radar/v1/sources", headers={"Authorization": f"Bearer {tampered}"})
    assert tampered_response.status_code == 401
    _error_contract_assertion(tampered_response.json())


def test_refresh_success_rotation_and_reuse_or_revoked_rejected():
    client = _client()
    first = _login(client)["json"]
    refreshed = client.post("/api/radar/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["refresh_token"] != first["refresh_token"]

    reused = client.post("/api/radar/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert reused.status_code == 401
    _error_contract_assertion(reused.json())

    logout = client.post("/api/radar/v1/auth/logout", json={"refresh_token": refreshed.json()["refresh_token"]})
    assert logout.status_code == 200
    revoked = client.post("/api/radar/v1/auth/refresh", json={"refresh_token": refreshed.json()["refresh_token"]})
    assert revoked.status_code == 401
    _error_contract_assertion(revoked.json())


def test_private_endpoints_require_authentication_and_admin_role():
    client = _client()
    for method, path in [("get", "/api/radar/v1/sources"), ("get", "/api/radar/v1/stats"), ("post", "/api/radar/v1/scheduler/run-once")]:
        response = getattr(client, method)(path)
        assert response.status_code == 401
        _error_contract_assertion(response.json())

    from radar.api.auth.tokens import issue_token_pair
    viewer_access, _, _ = issue_token_pair(user_id="1", role="viewer")
    forbidden = client.post("/api/radar/v1/scheduler/run-once", headers={"Authorization": f"Bearer {viewer_access}"})
    assert forbidden.status_code == 403
    _error_contract_assertion(forbidden.json())


def test_health_root_and_openapi_are_exempt_from_admin_auth():
    client = _client()
    assert client.get("/").status_code == 200
    assert client.get("/contracts/api/v1/openapi.json").status_code == 200
    assert client.get("/api/radar/v1/healthz").status_code == 200

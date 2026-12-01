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
    store: dict[str, SimpleNamespace] = {}

    def __init__(self, _session):
        pass

    def store_hash(self, *, jti: str, user_id: int, token_hash: str, expires_at):
        self.store[jti] = SimpleNamespace(
            jti=jti,
            token_hash=token_hash,
            user_id=user_id,
            expires_at=expires_at,
            revoked_at=None,
        )

    def find_by_jti(self, jti: str):
        return self.store.get(jti)

    def find_active_by_jti(self, jti: str):
        token = self.store.get(jti)
        if not token or token.revoked_at is not None:
            return None
        return token

    def revoke(self, token):
        token.revoked_at = datetime.now(timezone.utc)

    def revoke_all_for_user(self, user_id: int):
        for token in self.store.values():
            if token.user_id == user_id:
                token.revoked_at = datetime.now(timezone.utc)


class _FakeUsersRepo:
    user = SimpleNamespace(
        id=1,
        username="admin",
        role=SimpleNamespace(value="admin"),
        password_hash=hash_password("correct-password"),
        must_change_password=False,
        is_active=True,
    )

    def __init__(self, _session):
        pass

    def find_by_username(self, username: str):
        if username != "admin":
            return None
        return self.user

    def find_active_by_id(self, user_id: int):
        if user_id != self.user.id or not self.user.is_active:
            return None
        return self.user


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


def test_first_login_token_is_limited_until_password_changes():
    client = _client()
    user = _FakeUsersRepo.user
    original_hash = user.password_hash
    original_must_change = user.must_change_password
    user.must_change_password = True
    try:
        login = client.post(
            "/api/radar/v1/auth/login",
            json={"username": "admin", "password": "correct-password"},
        )
        assert login.status_code == 200
        assert login.json()["must_change_password"] is True
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        blocked = client.get("/api/radar/v1/stats/sources", headers=headers)
        assert blocked.status_code == 403
        assert blocked.json()["message"] == "Password change required"

        changed = client.post(
            "/api/radar/v1/auth/change-password",
            headers=headers,
            json={"current_password": "correct-password", "new_password": "StrongPassword9!"},
        )
        assert changed.status_code == 200
        assert user.must_change_password is False

        relogin = client.post(
            "/api/radar/v1/auth/login",
            json={"username": "admin", "password": "StrongPassword9!"},
        )
        assert relogin.status_code == 200
        assert relogin.json()["must_change_password"] is False
    finally:
        user.password_hash = original_hash
        user.must_change_password = original_must_change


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
    for method, path in [("get", "/api/radar/v1/sources"), ("get", "/api/radar/v1/stats/sources"), ("post", "/api/radar/v1/scheduler/run-once")]:
        response = getattr(client, method)(path)
        assert response.status_code == 401
        _error_contract_assertion(response.json())

    from radar.api.auth.tokens import issue_token_pair
    viewer_access, _, _ = issue_token_pair(user_id="1", role="viewer")
    forbidden = client.post("/api/radar/v1/scheduler/run-once", headers={"Authorization": f"Bearer {viewer_access}"})
    assert forbidden.status_code == 403
    _error_contract_assertion(forbidden.json())


def test_health_root_openapi_and_login_are_exempt_from_default_api_auth():
    client = _client()
    assert client.get("/").status_code == 200
    assert client.get("/contracts/api/v1/openapi.json").status_code == 200
    assert client.get("/api/radar/v1/healthz").status_code == 200
    assert _login(client)["status"] == 200


def test_readyz_is_protected_by_default_api_auth():
    client = _client()
    response = client.get("/api/radar/v1/readyz")
    assert response.status_code == 401
    _error_contract_assertion(response.json())


def test_custom_auth_exempt_paths_can_publish_specific_api_path_only():
    app = create_app(
        Settings(
            jwt_secret_key=JWT_SECRET,
            jwt_issuer=JWT_ISSUER,
            jwt_audience=JWT_AUDIENCE,
            auth_exempt_paths="auth/login",
        )
    )
    app.dependency_overrides.clear()

    from radar.api.deps import get_db

    app.dependency_overrides[get_db] = lambda: _FakeSession()
    client = TestClient(app)

    assert _login(client)["status"] == 200
    assert client.get("/api/radar/v1/healthz").status_code == 401
    assert client.get("/api/radar/v1/stats/sources").status_code == 401

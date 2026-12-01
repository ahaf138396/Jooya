"""JWT issuing, validation, and refresh-token hashing helpers."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException

from radar.config import Settings, get_settings

_SUPPORTED_ALGORITHMS = {"HS256"}
_REQUIRED_CLAIMS = {"sub", "role", "token_type", "jti", "iss", "aud", "iat", "nbf", "exp"}


@dataclass(frozen=True)
class TokenClaims:
    """Validated JWT claims needed by the Radar auth layer."""

    sub: str
    role: str
    token_type: str
    jti: str
    iss: str
    aud: str
    iat: int
    nbf: int
    exp: int
    must_change_password: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


_auth_settings: Settings | None = None


def configure_auth_settings(settings: Settings | None) -> None:
    """Set process-local auth settings for FastAPI app instances/tests."""
    global _auth_settings
    _auth_settings = settings


def get_auth_settings() -> Settings:
    return _auth_settings or get_settings()


def _settings():
    return get_auth_settings()


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    except (ValueError, TypeError) as exc:
        raise _unauthorized("Invalid token encoding") from exc


def _json_b64url_decode(raw: str) -> dict[str, Any]:
    try:
        decoded = json.loads(_b64url_decode(raw))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _unauthorized("Invalid token payload") from exc
    if not isinstance(decoded, dict):
        raise _unauthorized("Invalid token payload")
    return decoded


def _ensure_supported_algorithm(algorithm: str) -> None:
    if algorithm not in _SUPPORTED_ALGORITHMS:
        raise HTTPException(status_code=500, detail=f"Unsupported JWT algorithm: {algorithm}")


def hash_refresh_token(token: str) -> str:
    """Hash refresh tokens with an HMAC keyed by JWT_SECRET_KEY before DB storage."""
    secret = _settings().jwt_secret_key.encode("utf-8")
    return hmac.new(secret, token.encode("utf-8"), hashlib.sha256).hexdigest()


def _sign(payload: dict[str, Any]) -> str:
    settings = _settings()
    _ensure_supported_algorithm(settings.jwt_algorithm)
    header = {"alg": settings.jwt_algorithm, "typ": "JWT"}
    head = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{head}.{body}".encode("ascii")
    signature = hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{head}.{body}.{_b64url_encode(signature)}"


def _issue_token(
    *,
    sub: str,
    role: str,
    token_type: str,
    ttl: timedelta,
    jti: str | None = None,
    must_change_password: bool = False,
) -> str:
    settings = _settings()
    now = datetime.now(timezone.utc)
    now_ts = int(now.timestamp())
    payload = {
        "sub": sub,
        "role": role,
        "token_type": token_type,
        "jti": jti or str(uuid.uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now_ts,
        "nbf": now_ts,
        "exp": int((now + ttl).timestamp()),
        "must_change_password": must_change_password,
    }
    return _sign(payload)


def issue_access_token(*, user_id: str, role: str, must_change_password: bool = False) -> str:
    settings = _settings()
    return _issue_token(
        sub=user_id,
        role=role,
        token_type="access",
        ttl=timedelta(minutes=settings.jwt_access_ttl_minutes),
        must_change_password=must_change_password,
    )


def issue_refresh_token(
    *, user_id: str, role: str, jti: str | None = None, must_change_password: bool = False
) -> tuple[str, TokenClaims]:
    settings = _settings()
    token = _issue_token(
        sub=user_id,
        role=role,
        token_type="refresh",
        ttl=timedelta(days=settings.jwt_refresh_ttl_days),
        jti=jti,
        must_change_password=must_change_password,
    )
    return token, extract_claims(token, expected_type="refresh")


def issue_token_pair(
    *, user_id: str, role: str, must_change_password: bool = False
) -> tuple[str, str, dict[str, Any]]:
    access = issue_access_token(user_id=user_id, role=role, must_change_password=must_change_password)
    refresh, refresh_claims = issue_refresh_token(
        user_id=user_id,
        role=role,
        jti=str(uuid.uuid4()),
        must_change_password=must_change_password,
    )
    return access, refresh, refresh_claims.as_dict()


def extract_claims(token: str, *, expected_type: str) -> TokenClaims:
    """Validate a JWT signature and registered claims, then return typed auth claims."""
    settings = _settings()
    _ensure_supported_algorithm(settings.jwt_algorithm)

    parts = token.split(".")
    if len(parts) != 3:
        raise _unauthorized("Invalid token format")

    encoded_header, encoded_body, encoded_signature = parts
    header = _json_b64url_decode(encoded_header)
    if header.get("typ") != "JWT" or header.get("alg") != settings.jwt_algorithm:
        raise _unauthorized("Invalid token header")

    signing_input = f"{encoded_header}.{encoded_body}".encode("ascii")
    expected_signature = _b64url_encode(
        hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    )
    if not hmac.compare_digest(encoded_signature, expected_signature):
        raise _unauthorized("Invalid token signature")

    claims = _json_b64url_decode(encoded_body)
    missing_claims = sorted(_REQUIRED_CLAIMS - claims.keys())
    if missing_claims:
        raise _unauthorized(f"Missing token claims: {', '.join(missing_claims)}")

    now = int(datetime.now(timezone.utc).timestamp())
    try:
        exp = int(claims["exp"])
        nbf = int(claims["nbf"])
        iat = int(claims["iat"])
    except (TypeError, ValueError) as exc:
        raise _unauthorized("Invalid token time claims") from exc

    if now >= exp:
        raise _unauthorized("Token expired")
    if now < nbf:
        raise _unauthorized("Token not active")
    if claims["iss"] != settings.jwt_issuer:
        raise _unauthorized("Invalid token issuer")
    if claims["aud"] != settings.jwt_audience:
        raise _unauthorized("Invalid token audience")
    if claims["token_type"] != expected_type:
        raise _unauthorized("Invalid token type")

    return TokenClaims(
        sub=str(claims["sub"]),
        role=str(claims["role"]),
        token_type=str(claims["token_type"]),
        jti=str(claims["jti"]),
        iss=str(claims["iss"]),
        aud=str(claims["aud"]),
        iat=iat,
        nbf=nbf,
        exp=exp,
        must_change_password=bool(claims.get("must_change_password", False)),
    )


def decode_and_validate(token: str, expected_type: str) -> dict[str, Any]:
    """Backward-compatible dict wrapper for validated token claims."""
    return extract_claims(token, expected_type=expected_type).as_dict()

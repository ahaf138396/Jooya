from __future__ import annotations
import base64, hashlib, hmac, json, uuid
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from radar.config import get_settings

def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()

def _b64url_decode(raw: str) -> bytes:
    return base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4))

def _settings():
    return get_settings()

def hash_refresh_token(token: str) -> str:
    secret = _settings().jwt_secret_key
    return hashlib.sha256(f"{secret}:{token}".encode()).hexdigest()

def _sign(payload: dict) -> str:
    s = _settings()
    header = {"alg": s.jwt_algorithm, "typ": "JWT"}
    head = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{head}.{body}".encode()
    if s.jwt_algorithm != "HS256":
        raise HTTPException(status_code=500, detail="Unsupported JWT algorithm")
    sig = hmac.new(s.jwt_secret_key.encode(), signing_input, hashlib.sha256).digest()
    return f"{head}.{body}.{_b64url_encode(sig)}"

def _issue_token(*, sub: str, role: str, token_type: str, ttl: timedelta, jti: str | None = None) -> str:
    s = _settings(); now=datetime.now(timezone.utc)
    payload={"sub":sub,"role":role,"token_type":token_type,"jti":jti or str(uuid.uuid4()),"iss":s.jwt_issuer,"aud":s.jwt_audience,"iat":int(now.timestamp()),"nbf":int(now.timestamp()),"exp":int((now+ttl).timestamp())}
    return _sign(payload)

def issue_token_pair(*, user_id: str, role: str) -> tuple[str,str,dict]:
    s=_settings(); refresh_jti=str(uuid.uuid4())
    access=_issue_token(sub=user_id, role=role, token_type="access", ttl=timedelta(minutes=s.jwt_access_ttl_minutes))
    refresh=_issue_token(sub=user_id, role=role, token_type="refresh", ttl=timedelta(days=s.jwt_refresh_ttl_days), jti=refresh_jti)
    return access, refresh, decode_and_validate(refresh, "refresh")

def decode_and_validate(token: str, expected_type: str) -> dict:
    s = _settings()
    parts = token.split('.')
    if len(parts) != 3:
        raise HTTPException(status_code=401, detail="Invalid token format")
    head, body, sig = parts
    signing_input = f"{head}.{body}".encode()
    expected_sig = _b64url_encode(hmac.new(s.jwt_secret_key.encode(), signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=401, detail="Invalid token signature")
    claims = json.loads(_b64url_decode(body))
    now = int(datetime.now(timezone.utc).timestamp())
    for req in ["exp", "iss", "aud", "nbf", "sub", "jti", "token_type"]:
        if req not in claims:
            raise HTTPException(status_code=401, detail=f"Missing claim: {req}")
    if now >= int(claims["exp"]) or now < int(claims["nbf"]):
        raise HTTPException(status_code=401, detail="Token expired or not active")
    if claims["iss"] != s.jwt_issuer or claims["aud"] != s.jwt_audience:
        raise HTTPException(status_code=401, detail="Invalid token issuer/audience")
    if claims["token_type"] != expected_type:
        raise HTTPException(status_code=401, detail="Invalid token type")
    return claims

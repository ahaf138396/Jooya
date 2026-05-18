from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from radar.api.auth.schemas import LoginRequest, LogoutRequest, RefreshRequest, TokenPairResponse
from radar.api.auth.tokens import decode_and_validate, hash_refresh_token, issue_token_pair
from radar.api.deps import get_db
from radar.domain.services.auth_service import verify_password
from radar.infra.repositories.auth_audit_repo import AuthAuditRepository
from radar.infra.repositories.auth_refresh_tokens_repo import AuthRefreshTokensRepository
from radar.infra.repositories.users_repo import UsersRepository

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post('/login', response_model=TokenPairResponse)
def login(payload: LoginRequest, request: Request, session: Session = Depends(get_db)):
    users_repo = UsersRepository(session)
    audit_repo = AuthAuditRepository(session)
    user = users_repo.find_by_username(payload.username)
    if not user or not verify_password(payload.password, user.password_hash):
        audit_repo.log(username=payload.username, event_type="login", success=False, reason="invalid_credentials", ip_address=request.client.host if request.client else None)
        session.commit()
        raise HTTPException(status_code=401, detail='Invalid credentials')
    if user.must_change_password:
        audit_repo.log(user_id=user.id, username=user.username, event_type="login", success=False, reason="password_change_required", ip_address=request.client.host if request.client else None)
        session.commit()
        raise HTTPException(status_code=403, detail='Password change required before login')
    access, refresh, refresh_claims = issue_token_pair(user_id=str(user.id), role=user.role.value)
    tokens_repo = AuthRefreshTokensRepository(session)
    tokens_repo.store_hash(jti=refresh_claims['jti'], user_id=user.id, token_hash=hash_refresh_token(refresh), expires_at=datetime.fromtimestamp(refresh_claims['exp'], tz=timezone.utc))
    audit_repo.log(user_id=user.id, username=user.username, event_type="login", success=True, ip_address=request.client.host if request.client else None)
    session.commit()
    return TokenPairResponse(access_token=access, refresh_token=refresh)

@router.post('/refresh', response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshRequest, session: Session = Depends(get_db)):
    claims=decode_and_validate(payload.refresh_token, 'refresh')
    repo=AuthRefreshTokensRepository(session)
    stored=repo.find_active_by_jti(claims['jti'])
    if not stored or stored.token_hash != hash_refresh_token(payload.refresh_token):
        raise HTTPException(status_code=401, detail='Refresh token invalid or revoked')
    repo.revoke(stored)
    access, refresh, refresh_claims = issue_token_pair(user_id=claims['sub'], role=claims.get('role','admin'))
    repo.store_hash(jti=refresh_claims['jti'], user_id=stored.user_id, token_hash=hash_refresh_token(refresh), expires_at=datetime.fromtimestamp(refresh_claims['exp'], tz=timezone.utc))
    session.commit()
    return TokenPairResponse(access_token=access, refresh_token=refresh)

@router.post('/logout')
def logout(payload: LogoutRequest, request: Request, session: Session = Depends(get_db)):
    claims=decode_and_validate(payload.refresh_token, 'refresh')
    repo=AuthRefreshTokensRepository(session)
    audit_repo = AuthAuditRepository(session)
    stored=repo.find_active_by_jti(claims['jti'])
    if stored:
        repo.revoke(stored)
        audit_repo.log(user_id=stored.user_id, username=claims['sub'], event_type="logout", success=True, ip_address=request.client.host if request.client else None)
        session.commit()
    return {"status":"ok"}

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from radar.api.auth.schemas import LoginRequest, LogoutRequest, RefreshRequest, TokenPairResponse
from radar.api.auth.tokens import decode_and_validate, hash_refresh_token, issue_token_pair
from radar.api.deps import get_db
from radar.config import get_settings
from radar.infra.repositories.refresh_tokens_repo import RefreshTokensRepository

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post('/login', response_model=TokenPairResponse)
def login(payload: LoginRequest, session: Session = Depends(get_db)):
    settings=get_settings()
    if payload.password != settings.radar_admin_token:
        raise HTTPException(status_code=401, detail='Invalid credentials')
    access, refresh, refresh_claims = issue_token_pair(user_id=payload.username, role='admin')
    repo=RefreshTokensRepository(session)
    repo.add(jti=refresh_claims['jti'], user_id=payload.username, token_hash=hash_refresh_token(refresh), expires_at=datetime.fromtimestamp(refresh_claims['exp'], tz=timezone.utc))
    session.commit()
    return TokenPairResponse(access_token=access, refresh_token=refresh)

@router.post('/refresh', response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshRequest, session: Session = Depends(get_db)):
    claims=decode_and_validate(payload.refresh_token, 'refresh')
    repo=RefreshTokensRepository(session)
    stored=repo.get_active_by_jti(claims['jti'])
    if not stored or stored.token_hash != hash_refresh_token(payload.refresh_token):
        raise HTTPException(status_code=401, detail='Refresh token invalid or revoked')
    repo.revoke(stored)
    access, refresh, refresh_claims = issue_token_pair(user_id=claims['sub'], role=claims.get('role','admin'))
    repo.add(jti=refresh_claims['jti'], user_id=claims['sub'], token_hash=hash_refresh_token(refresh), expires_at=datetime.fromtimestamp(refresh_claims['exp'], tz=timezone.utc))
    session.commit()
    return TokenPairResponse(access_token=access, refresh_token=refresh)

@router.post('/logout')
def logout(payload: LogoutRequest, session: Session = Depends(get_db)):
    claims=decode_and_validate(payload.refresh_token, 'refresh')
    repo=RefreshTokensRepository(session)
    stored=repo.get_active_by_jti(claims['jti'])
    if stored:
        repo.revoke(stored); session.commit()
    return {"status":"ok"}

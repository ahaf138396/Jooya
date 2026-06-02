from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from radar.api.auth.schemas import (
    AuthMeResponse,
    AuthMeUpdateRequest,
    AuthStatusResponse,
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenPairResponse,
)
from radar.api.auth.tokens import decode_and_validate, get_auth_settings, hash_refresh_token, issue_token_pair
from radar.api.deps import get_db, require_authenticated_user
from radar.domain.services.auth_service import hash_password, verify_password, verify_password_with_rehash
from radar.infra.repositories.auth_audit_repo import AuthAuditRepository
from radar.infra.repositories.auth_refresh_tokens_repo import AuthRefreshTokensRepository
from radar.infra.repositories.users_repo import UsersRepository

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post('/login', response_model=TokenPairResponse)
def login(payload: LoginRequest, request: Request, session: Session = Depends(get_db)):
    users_repo = UsersRepository(session)
    audit_repo = AuthAuditRepository(session)
    user = users_repo.find_by_username(payload.username)
    if not user:
        audit_repo.log(username=payload.username, event_type="login", success=False, reason="invalid_credentials", ip_address=request.client.host if request.client else None)
        session.commit()
        raise HTTPException(status_code=401, detail='Invalid credentials')

    verified, upgraded_hash = verify_password_with_rehash(payload.password, user.password_hash)
    if not verified:
        audit_repo.log(username=payload.username, event_type="login", success=False, reason="invalid_credentials", ip_address=request.client.host if request.client else None)
        session.commit()
        raise HTTPException(status_code=401, detail='Invalid credentials')

    if upgraded_hash:
        user.password_hash = upgraded_hash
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

@router.post("/refresh", response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshRequest, session: Session = Depends(get_db)):
    claims = decode_and_validate(payload.refresh_token, "refresh")
    settings = get_auth_settings()
    tokens_repo = AuthRefreshTokensRepository(session)
    users_repo = UsersRepository(session)

    stored = tokens_repo.find_by_jti(claims["jti"])
    if not stored:
        raise HTTPException(status_code=401, detail="Refresh token invalid or revoked")

    presented_hash = hash_refresh_token(payload.refresh_token)
    if stored.revoked_at is not None or stored.token_hash != presented_hash:
        if settings.jwt_refresh_revoke_all_on_reuse:
            tokens_repo.revoke_all_for_user(stored.user_id)
            session.commit()
        raise HTTPException(status_code=401, detail="Refresh token invalid or revoked")

    active_stored = tokens_repo.find_active_by_jti(claims["jti"])
    if not active_stored:
        raise HTTPException(status_code=401, detail="Refresh token invalid or revoked")

    user = users_repo.find_active_by_id(stored.user_id)
    if not user:
        tokens_repo.revoke(stored)
        session.commit()
        raise HTTPException(status_code=401, detail="Refresh token invalid or revoked")

    tokens_repo.revoke(stored)

    access, refresh, refresh_claims = issue_token_pair(user_id=str(user.id), role=user.role.value)
    tokens_repo.store_hash(
        jti=refresh_claims["jti"],
        user_id=user.id,
        token_hash=hash_refresh_token(refresh),
        expires_at=datetime.fromtimestamp(refresh_claims["exp"], tz=timezone.utc),
    )
    session.commit()
    return TokenPairResponse(access_token=access, refresh_token=refresh)


@router.post("/logout", response_model=AuthStatusResponse)
def logout(payload: LogoutRequest, request: Request, session: Session = Depends(get_db)):
    claims = decode_and_validate(payload.refresh_token, "refresh")
    tokens_repo = AuthRefreshTokensRepository(session)
    audit_repo = AuthAuditRepository(session)
    stored = tokens_repo.find_active_by_jti(claims["jti"])
    if stored and stored.token_hash == hash_refresh_token(payload.refresh_token):
        tokens_repo.revoke(stored)
        audit_repo.log(
            user_id=stored.user_id,
            username=claims["sub"],
            event_type="logout",
            success=True,
            ip_address=request.client.host if request.client else None,
        )
        session.commit()
    return AuthStatusResponse(status="ok")


@router.get('/me', response_model=AuthMeResponse)
def get_me(user_claims: dict = Depends(require_authenticated_user), session: Session = Depends(get_db)):
    users_repo = UsersRepository(session)
    user = users_repo.find_active_by_id(int(user_claims['sub']))
    if not user:
        raise HTTPException(status_code=404, detail='User not found')
    return AuthMeResponse(
        id=user.id,
        username=user.username,
        role=user.role.value,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
    )


@router.patch('/me', response_model=AuthMeResponse)
def update_me(
    payload: AuthMeUpdateRequest,
    request: Request,
    user_claims: dict = Depends(require_authenticated_user),
    session: Session = Depends(get_db),
):
    users_repo = UsersRepository(session)
    audit_repo = AuthAuditRepository(session)
    user = users_repo.find_active_by_id(int(user_claims['sub']))
    if not user:
        raise HTTPException(status_code=404, detail='User not found')

    normalized_username = payload.username.strip()
    if not normalized_username:
        raise HTTPException(status_code=422, detail='Username cannot be empty')

    existing = users_repo.find_by_username_any_status(normalized_username)
    if existing and existing.id != user.id:
        audit_repo.log(
            user_id=user.id,
            username=user.username,
            event_type="profile_update",
            success=False,
            reason="username_already_exists",
            ip_address=request.client.host if request.client else None,
        )
        session.commit()
        raise HTTPException(status_code=409, detail='Username already exists')

    user.username = normalized_username
    audit_repo.log(
        user_id=user.id,
        username=user.username,
        event_type="profile_update",
        success=True,
        ip_address=request.client.host if request.client else None,
    )
    session.commit()
    return AuthMeResponse(
        id=user.id,
        username=user.username,
        role=user.role.value,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
    )


@router.post('/change-password', response_model=AuthStatusResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user_claims: dict = Depends(require_authenticated_user),
    session: Session = Depends(get_db),
):
    users_repo = UsersRepository(session)
    audit_repo = AuthAuditRepository(session)
    tokens_repo = AuthRefreshTokensRepository(session)
    user = users_repo.find_active_by_id(int(user_claims['sub']))
    if not user:
        raise HTTPException(status_code=404, detail='User not found')

    if not verify_password(payload.current_password, user.password_hash):
        audit_repo.log(
            user_id=user.id,
            username=user.username,
            event_type="change_password",
            success=False,
            reason="invalid_current_password",
            ip_address=request.client.host if request.client else None,
        )
        session.commit()
        raise HTTPException(status_code=401, detail='Current password is incorrect')

    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=422, detail='New password must be different from current password')

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    tokens_repo.revoke_all_for_user(user.id)
    audit_repo.log(
        user_id=user.id,
        username=user.username,
        event_type="change_password",
        success=True,
        ip_address=request.client.host if request.client else None,
    )
    session.commit()
    return AuthStatusResponse(status="ok")

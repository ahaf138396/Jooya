from datetime import datetime, timezone
from sqlalchemy.orm import Session
from radar.domain.models import AuthRefreshToken


class AuthRefreshTokensRepository:
    def __init__(self, session: Session):
        self.session = session

    def store_hash(self, *, jti: str, user_id: int, token_hash: str, expires_at: datetime) -> AuthRefreshToken:
        token = AuthRefreshToken(jti=jti, user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self.session.add(token)
        self.session.flush()
        return token

    def find_by_jti(self, jti: str) -> AuthRefreshToken | None:
        return self.session.query(AuthRefreshToken).filter(AuthRefreshToken.jti == jti).first()

    def find_active_by_jti(self, jti: str) -> AuthRefreshToken | None:
        now = datetime.now(timezone.utc)
        return (
            self.session.query(AuthRefreshToken)
            .filter(
                AuthRefreshToken.jti == jti,
                AuthRefreshToken.revoked_at.is_(None),
                AuthRefreshToken.expires_at > now,
            )
            .first()
        )

    def revoke(self, token: AuthRefreshToken) -> None:
        token.revoked_at = datetime.now(timezone.utc)

    def revoke_all_for_user(self, user_id: int) -> None:
        now = datetime.now(timezone.utc)
        tokens = self.session.query(AuthRefreshToken).filter(AuthRefreshToken.user_id == user_id, AuthRefreshToken.revoked_at.is_(None)).all()
        for token in tokens:
            token.revoked_at = now

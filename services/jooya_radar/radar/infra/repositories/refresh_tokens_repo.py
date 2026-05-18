from datetime import datetime, timezone
from sqlalchemy.orm import Session
from radar.domain.models import RefreshToken

class RefreshTokensRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, *, jti: str, user_id: str, token_hash: str, expires_at: datetime) -> RefreshToken:
        token = RefreshToken(jti=jti, user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self.session.add(token)
        self.session.flush()
        return token

    def get_active_by_jti(self, jti: str) -> RefreshToken | None:
        return self.session.query(RefreshToken).filter(RefreshToken.jti==jti, RefreshToken.revoked_at.is_(None)).first()

    def revoke(self, token: RefreshToken) -> None:
        token.revoked_at = datetime.now(timezone.utc)

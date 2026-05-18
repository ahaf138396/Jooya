from sqlalchemy.orm import Session
from radar.domain.models import AuthAuditLog


class AuthAuditRepository:
    def __init__(self, session: Session):
        self.session = session

    def log(self, *, username: str, event_type: str, success: bool, user_id: int | None = None, reason: str | None = None, ip_address: str | None = None) -> AuthAuditLog:
        row = AuthAuditLog(user_id=user_id, username=username, event_type=event_type, success=success, reason=reason, ip_address=ip_address)
        self.session.add(row)
        self.session.flush()
        return row

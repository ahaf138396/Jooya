from sqlalchemy.orm import Session
from radar.domain.models import User


class UsersRepository:
    def __init__(self, session: Session):
        self.session = session

    def find_by_username(self, username: str) -> User | None:
        return self.session.query(User).filter(User.username == username, User.is_active.is_(True)).first()

    def find_active_by_id(self, user_id: int) -> User | None:
        return self.session.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()

    def find_by_username_any_status(self, username: str) -> User | None:
        return self.session.query(User).filter(User.username == username).first()

"""Simple transaction boundary abstraction."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy.orm import Session


class UnitOfWork:
    def __init__(self, session: Session) -> None:
        self.session = session

    @contextmanager
    def transactional(self) -> Iterator[None]:
        if self.session.in_transaction():
            yield
            return
        with self.session.begin():
            yield

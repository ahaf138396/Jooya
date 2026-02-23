"""Repository for robots cache operations."""
from __future__ import annotations

from datetime import datetime
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.domain.models import RobotsCache


class RobotsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_host(self, host: str) -> Optional[RobotsCache]:
        stmt = select(RobotsCache).where(RobotsCache.host == host)
        return self.session.execute(stmt).scalar_one_or_none()

    def upsert(self, cache: RobotsCache) -> RobotsCache:
        self.session.add(cache)
        self.session.commit()
        self.session.refresh(cache)
        return cache

    def hosts_needing_refresh(self, now: datetime) -> Iterable[str]:
        stmt = select(RobotsCache.host).where((RobotsCache.expires_at == None) | (RobotsCache.expires_at <= now))  # noqa: E711
        return [row[0] for row in self.session.execute(stmt).all()]

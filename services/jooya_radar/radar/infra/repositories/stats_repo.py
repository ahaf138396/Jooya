"""Repository for source stats aggregation."""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from radar.domain.models import FrontierStatus, SourceStats


class StatsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert(self, stats: SourceStats) -> SourceStats:
        self.session.add(stats)
        self.session.commit()
        self.session.refresh(stats)
        return stats

    def get_by_source_id(self, source_id: int) -> SourceStats | None:
        stmt = select(SourceStats).where(SourceStats.source_id == source_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def list(self) -> Iterable[SourceStats]:
        return self.session.execute(select(SourceStats)).scalars().all()

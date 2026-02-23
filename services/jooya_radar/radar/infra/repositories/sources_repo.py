"""Repository for source management."""
from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from radar.domain.models import Source, SourceKind


class SourcesRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, source: Source) -> Source:
        self.session.add(source)
        self.session.commit()
        self.session.refresh(source)
        return source

    def get(self, source_id: int) -> Optional[Source]:
        return self.session.get(Source, source_id)

    def get_by_seed_and_kind(self, seed_url: str, kind: SourceKind) -> Optional[Source]:
        stmt = select(Source).where(Source.seed_url == seed_url, Source.kind == kind)
        return self.session.execute(stmt).scalar_one_or_none()

    def list(self, *, is_active: Optional[bool] = None, kind: Optional[SourceKind] = None) -> Iterable[Source]:
        stmt = self._filtered_query(is_active=is_active, kind=kind)
        return self.session.execute(stmt).scalars().all()

    def list_paginated(
        self, *, is_active: Optional[bool] = None, kind: Optional[SourceKind] = None, page: int = 1, page_size: int = 20
    ) -> tuple[list[Source], int]:
        stmt = self._filtered_query(is_active=is_active, kind=kind)
        total = self.session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        offset = max(page - 1, 0) * page_size
        paginated_stmt = stmt.offset(offset).limit(page_size)
        items = self.session.execute(paginated_stmt).scalars().all()
        return items, total

    def _filtered_query(self, *, is_active: Optional[bool], kind: Optional[SourceKind]):
        stmt = select(Source)
        if is_active is not None:
            stmt = stmt.where(Source.is_active == is_active)
        if kind is not None:
            stmt = stmt.where(Source.kind == kind)
        return stmt

    def update(self, source: Source, **updates) -> Source:
        for key, value in updates.items():
            setattr(source, key, value)
        self.session.add(source)
        self.session.commit()
        self.session.refresh(source)
        return source

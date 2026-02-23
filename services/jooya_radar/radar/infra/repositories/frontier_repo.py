"""Repository for URL frontier operations."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Optional

from sqlalchemy import Select, and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from radar.domain.models import FrontierStatus, TaskKind, UrlFrontier


class FrontierRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert_frontier_entry(
        self,
        *,
        url: str,
        source_id: int,
        task_kind: TaskKind,
        depth: int,
        priority: int,
        status: FrontierStatus,
        scheduled_for: Optional[datetime] = None,
        force_recrawl: bool = False,
    ) -> UrlFrontier:
        now = datetime.now(timezone.utc)
        normal_update_allowed_statuses = [
            FrontierStatus.PENDING,
            FrontierStatus.DONE,
            FrontierStatus.FAILED,
            FrontierStatus.SKIPPED_ROBOTS,
        ]
        update_values = {
            "status": status,
            "priority": priority,
            "scheduled_for": scheduled_for,
            "last_scheduled_at": now,
        }

        if force_recrawl:
            update_values.update(
                {
                    "status": FrontierStatus.SCHEDULED,
                    "fail_count": 0,
                    "last_http_status": None,
                    "last_error_code": None,
                    "error_category": None,
                }
            )

        conflict_kwargs = {
            "index_elements": [UrlFrontier.url, UrlFrontier.source_id, UrlFrontier.task_kind],
            "set_": update_values,
        }
        if not force_recrawl:
            conflict_kwargs["where"] = UrlFrontier.status.in_(normal_update_allowed_statuses)

        stmt = (
            insert(UrlFrontier)
            .values(
                url=url,
                source_id=source_id,
                task_kind=task_kind,
                depth=depth,
                priority=priority,
                status=status,
                scheduled_for=scheduled_for,
                last_scheduled_at=now,
            )
            .on_conflict_do_update(**conflict_kwargs)
            .returning(UrlFrontier)
        )
        result = self.session.execute(stmt)
        self.session.commit()
        return result.scalar_one()

    def list_for_recrawl(self, source_id: int, limit: int, ready_at: datetime) -> Iterable[UrlFrontier]:
        stmt: Select[UrlFrontier] = (
            select(UrlFrontier)
            .where(
                UrlFrontier.source_id == source_id,
                UrlFrontier.status.in_([FrontierStatus.DONE, FrontierStatus.FAILED]),
                UrlFrontier.updated_at <= ready_at,
            )
            .limit(limit)
        )
        return self.session.execute(stmt).scalars().all()

    def mark_scheduled(self, entry: UrlFrontier, scheduled_for: datetime) -> UrlFrontier:
        entry.status = FrontierStatus.SCHEDULED
        entry.scheduled_for = scheduled_for
        entry.last_scheduled_at = datetime.now(timezone.utc)
        self.session.add(entry)
        self.session.commit()
        self.session.refresh(entry)
        return entry

    def sample(self, *, source_id: Optional[int] = None, status: Optional[FrontierStatus] = None, limit: int = 10) -> Iterable[UrlFrontier]:
        stmt = select(UrlFrontier)
        if source_id is not None:
            stmt = stmt.where(UrlFrontier.source_id == source_id)
        if status is not None:
            stmt = stmt.where(UrlFrontier.status == status)
        stmt = stmt.limit(limit)
        return self.session.execute(stmt).scalars().all()

    def counts_by_status(self, source_id: int) -> dict[FrontierStatus, int]:
        stmt = select(UrlFrontier.status, func.count()).where(UrlFrontier.source_id == source_id).group_by(UrlFrontier.status)
        rows = self.session.execute(stmt).all()
        return {status: count for status, count in rows}

    def count_all(self, source_id: int) -> int:
        stmt = select(func.count()).where(UrlFrontier.source_id == source_id)
        return self.session.execute(stmt).scalar_one()

    def count_failed(self, source_id: int) -> int:
        stmt = select(func.count()).where(UrlFrontier.source_id == source_id, UrlFrontier.status == FrontierStatus.FAILED)
        return self.session.execute(stmt).scalar_one()

    def last_updated_for_status(self, source_id: int, status: FrontierStatus) -> Optional[datetime]:
        stmt = (
            select(func.max(UrlFrontier.updated_at))
            .where(UrlFrontier.source_id == source_id, UrlFrontier.status == status)
            .limit(1)
        )
        return self.session.execute(stmt).scalar_one_or_none()

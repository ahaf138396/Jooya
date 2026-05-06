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
        correlation_id: Optional[str] = None,
    ) -> UrlFrontier:
        now = datetime.now(timezone.utc)
        result = self.upsert_frontier_entries(
            [
                {
                    "url": url,
                    "source_id": source_id,
                    "task_kind": task_kind,
                    "depth": depth,
                    "priority": priority,
                    "status": status,
                    "scheduled_for": scheduled_for,
                    "force_recrawl": force_recrawl,
                    "correlation_id": correlation_id,
                }
            ],
            now=now,
            return_rows=True,
        )
        return result[0]

    def upsert_frontier_entries(
        self,
        entries: list[dict],
        *,
        now: Optional[datetime] = None,
        return_rows: bool = False,
    ) -> list[UrlFrontier]:
        if not entries:
            return []
        now = now or datetime.now(timezone.utc)
        normal_update_allowed_statuses = [
            FrontierStatus.PENDING,
            FrontierStatus.DONE,
            FrontierStatus.FAILED,
            FrontierStatus.SKIPPED_ROBOTS,
        ]
        grouped_entries: dict[bool, list[dict]] = {False: [], True: []}
        for entry in entries:
            grouped_entries[entry.get("force_recrawl", False)].append(entry)

        rows: list[UrlFrontier] = []
        for force_recrawl, batch in grouped_entries.items():
            if not batch:
                continue

            insert_rows = [
                {
                    "url": entry["url"],
                    "source_id": entry["source_id"],
                    "task_kind": entry["task_kind"],
                    "depth": entry["depth"],
                    "priority": entry["priority"],
                    "status": entry["status"],
                    "scheduled_for": entry.get("scheduled_for"),
                    "last_scheduled_at": now,
                    "correlation_id": entry.get("correlation_id"),
                }
                for entry in batch
            ]
            base_insert = insert(UrlFrontier).values(insert_rows)
            update_values = {
                "priority": base_insert.excluded.priority,
                "scheduled_for": base_insert.excluded.scheduled_for,
                "last_scheduled_at": base_insert.excluded.last_scheduled_at,
                "correlation_id": base_insert.excluded.correlation_id,
            }
            conflict_kwargs = {"index_elements": [UrlFrontier.url, UrlFrontier.source_id, UrlFrontier.task_kind]}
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
            else:
                update_values["status"] = base_insert.excluded.status
                conflict_kwargs["where"] = UrlFrontier.status.in_(normal_update_allowed_statuses)

            stmt = base_insert.on_conflict_do_update(set_=update_values, **conflict_kwargs)
            if return_rows:
                stmt = stmt.returning(UrlFrontier)

            result = self.session.execute(stmt)
            if return_rows:
                rows.extend(result.scalars().all())
        return rows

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

"""Repository helpers for persisting API error events."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from radar.domain.models import ApiErrorEvent


def add_api_error_event(
    session: Session,
    *,
    trace_id: str | None,
    path: str,
    method: str,
    status_code: int,
    error_code: str | None,
    message: str,
) -> None:
    """Persist a single API error event."""
    session.add(
        ApiErrorEvent(
            trace_id=trace_id,
            path=path,
            method=method,
            status_code=status_code,
            error_code=error_code,
            message=message,
        )
    )


def purge_expired_api_error_events(session: Session, retention_days: int = 30) -> int:
    """Delete error events older than retention_days and return deleted row count."""
    threshold = datetime.now(timezone.utc) - timedelta(days=retention_days)
    result = session.execute(delete(ApiErrorEvent).where(ApiErrorEvent.created_at < threshold))
    return int(result.rowcount or 0)

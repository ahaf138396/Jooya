"""Shared machine-readable API error contracts for route responses."""
from __future__ import annotations

from typing import Any

from radar.api import schemas

ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    400: {
        "model": schemas.ErrorResponse,
        "description": "Bad Request",
    },
    422: {
        "model": schemas.ErrorResponse,
        "description": "Unprocessable Entity",
    },
    500: {
        "model": schemas.ErrorResponse,
        "description": "Internal Server Error",
    },
}

NOT_FOUND_ERROR_RESPONSE: dict[int, dict[str, Any]] = {
    404: {
        "model": schemas.ErrorResponse,
        "description": "Not Found",
    },
}


def build_error_detail(
    error_code: str,
    message: str,
    *,
    detail: Any = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Build a predictable machine-readable payload for HTTPException.detail."""
    return {
        "error_code": error_code,
        "message": message,
        "detail": detail,
        "trace_id": trace_id,
    }


def with_not_found() -> dict[int, dict[str, Any]]:
    """Return shared default error responses including 404."""
    return {**ERROR_RESPONSES, **NOT_FOUND_ERROR_RESPONSE}

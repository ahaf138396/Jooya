"""FastAPI application entrypoint for Radar."""
from __future__ import annotations

import time
import uuid
import re
import json
from typing import Any
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from radar.api import schemas
from radar.api.routes import auth, debug, discovery, health, scheduler, sources, stats
from radar.config import Settings, get_settings
from radar.infra.db import SessionLocal
from radar.api.deps import require_authenticated_user
from radar.infra.repositories.api_error_events_repo import add_api_error_event, purge_expired_api_error_events
from radar.logging_config import configure_logging

logger = configure_logging()
API_PREFIX = "/api/radar/v1"
OPENAPI_CONTRACT_PATH = "/contracts/api/v1/openapi.json"
SENSITIVE_KEYS = {
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "set-cookie",
    "email",
    "phone",
    "ssn",
    "national_id",
}
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
BEARER_PATTERN = re.compile(r"(?i)bearer\s+[a-z0-9\-\._~\+\/]+=*")
LONG_SECRET_PATTERN = re.compile(r"\b[a-zA-Z0-9_\-]{24,}\b")


def _build_error_response_payload(
    *,
    error_code: str,
    message: str,
    detail: Any = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Create API error payloads conforming to schemas.ErrorResponse."""
    return schemas.ErrorResponse(
        error_code=error_code,
        message=message,
        detail=detail,
        trace_id=trace_id,
    ).model_dump()


def _get_trace_id(request: Request) -> str | None:
    trace_id = getattr(request.state, "trace_id", None)
    if trace_id:
        return trace_id
    return request.headers.get("x-request-id") or request.headers.get("x-correlation-id")


def _validated_incoming_trace_id(request: Request) -> str | None:
    incoming_trace_id = request.headers.get("X-Trace-Id")
    if not incoming_trace_id:
        return None
    try:
        return str(uuid.UUID(incoming_trace_id))
    except ValueError:
        return None


def _map_value_error_code(exc: ValueError) -> str:
    text = str(exc).lower()
    if "validation" in text:
        return "validation_error"
    return "invalid_input"


def _coerce_http_exception_payload(exc: HTTPException) -> dict[str, Any]:
    """Normalize HTTPException.detail into our ErrorResponse contract."""
    if isinstance(exc.detail, dict):
        return _build_error_response_payload(
            error_code=str(exc.detail.get("error_code") or f"http_{exc.status_code}"),
            message=str(exc.detail.get("message") or str(exc.detail) or "HTTP error"),
            detail=exc.detail.get("detail"),
            trace_id=exc.detail.get("trace_id"),
        )

    detail_text = str(exc.detail) if exc.detail is not None else None
    return _build_error_response_payload(
        error_code=f"http_{exc.status_code}",
        message=detail_text or "HTTP error",
        detail=None,
    )


def _sanitize_text(value: str) -> str:
    sanitized = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", value)
    sanitized = BEARER_PATTERN.sub("Bearer [REDACTED_TOKEN]", sanitized)
    sanitized = LONG_SECRET_PATTERN.sub("[REDACTED_SECRET]", sanitized)
    return sanitized


def _sanitize_detail(detail: Any) -> Any:
    if isinstance(detail, dict):
        sanitized: dict[str, Any] = {}
        for key, value in detail.items():
            if str(key).lower() in SENSITIVE_KEYS:
                sanitized[str(key)] = "[REDACTED]"
            else:
                sanitized[str(key)] = _sanitize_detail(value)
        return sanitized
    if isinstance(detail, list):
        return [_sanitize_detail(item) for item in detail]
    if isinstance(detail, tuple):
        return tuple(_sanitize_detail(item) for item in detail)
    if isinstance(detail, str):
        return _sanitize_text(detail)
    return detail


def _build_sanitized_message_for_storage(payload: dict[str, Any]) -> str:
    sanitized_message = _sanitize_text(str(payload.get("message") or "HTTP error"))
    sanitized_detail = _sanitize_detail(payload.get("detail"))
    if sanitized_detail in (None, "", [], {}):
        return sanitized_message[:2000]
    compact_detail = json.dumps(sanitized_detail, ensure_ascii=False, default=str)
    return f"{sanitized_message} | detail={compact_detail}"[:2000]


def _record_api_error_event(request: Request, *, status_code: int, payload: dict[str, Any]) -> None:
    if not 400 <= status_code <= 599:
        return
    message = _build_sanitized_message_for_storage(payload)
    try:
        with SessionLocal() as session:
            add_api_error_event(
                session,
                trace_id=payload.get("trace_id") or _get_trace_id(request),
                path=request.url.path,
                method=request.method,
                status_code=status_code,
                error_code=str(payload.get("error_code")) if payload.get("error_code") else None,
                message=message,
            )
            purge_expired_api_error_events(session, retention_days=30)
            session.commit()
    except SQLAlchemyError:
        logger.warning(
            "Failed to persist api_error_event",
            extra={"path": request.url.path, "method": request.method, "trace_id": _get_trace_id(request)},
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(
        title="Jooya Radar",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=OPENAPI_CONTRACT_PATH,
    )

    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)

    protected_api_router = APIRouter(prefix=API_PREFIX, dependencies=[Depends(require_authenticated_user)])
    protected_api_router.include_router(sources.router)
    protected_api_router.include_router(discovery.router)
    protected_api_router.include_router(scheduler.router)
    protected_api_router.include_router(stats.router)
    protected_api_router.include_router(debug.router)
    app.include_router(protected_api_router)

    rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)
    rate_limit_window_seconds = max(settings.rate_limit_window_seconds, 1)
    rate_limit_max_requests = max(settings.rate_limit_max_requests, 1)

    # TODO(production): replace this in-memory limiter with a shared backend
    # (e.g., Redis) to enforce limits consistently across multiple processes/pods.

    def _resolve_rate_limit_identity(request: Request) -> str:
        auth_header = request.headers.get("Authorization", "").strip()
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            if token:
                return f"token:{token}"
        forwarded_for = request.headers.get("X-Forwarded-For", "")
        if forwarded_for.strip():
            ip = forwarded_for.split(",")[0].strip()
            if ip:
                return f"ip:{ip}"
        client_ip = request.client.host if request.client else "unknown"
        return f"ip:{client_ip}"

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        identity = _resolve_rate_limit_identity(request)
        key = f"{identity}:{request.url.path}"
        now = time.monotonic()
        bucket = rate_limit_buckets[key]
        window_start = now - rate_limit_window_seconds

        while bucket and bucket[0] <= window_start:
            bucket.popleft()

        if len(bucket) >= rate_limit_max_requests:
            retry_after_seconds = max(1, int(bucket[0] + rate_limit_window_seconds - now))
            payload = _build_error_response_payload(
                error_code="rate_limit_exceeded",
                message="Too many requests.",
                detail=f"Rate limit exceeded. Try again in {retry_after_seconds} seconds.",
                trace_id=_get_trace_id(request),
            )
            _record_api_error_event(request, status_code=429, payload=payload)
            return JSONResponse(
                status_code=429,
                content=payload,
                headers={"Retry-After": str(retry_after_seconds)},
            )

        bucket.append(now)
        return await call_next(request)

    exempt_paths = {path.rstrip("/") or "/" for path in settings.resolved_auth_exempt_paths}
    exempt_paths.update({"/", OPENAPI_CONTRACT_PATH})

    @app.middleware("http")
    async def api_auth_middleware(request: Request, call_next):
        normalized_path = request.url.path.rstrip("/") or "/"
        if normalized_path.startswith(API_PREFIX) and normalized_path not in exempt_paths and not normalized_path.startswith(f"{API_PREFIX}/auth"):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.lower().startswith("bearer "):
                payload = _build_error_response_payload(error_code="unauthorized", message="Unauthorized.", trace_id=_get_trace_id(request))
                return JSONResponse(status_code=401, content=payload)
        return await call_next(request)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request.state.trace_id = _validated_incoming_trace_id(request) or str(uuid.uuid4())
        start_time = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "Unhandled exception during request",
                extra={
                    "path": request.url.path,
                    "method": request.method,
                    "trace_id": _get_trace_id(request),
                },
            )
            raise

        process_time_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            "API request %s %s -> %s in %.2fms",
            request.method,
            request.url.path,
            response.status_code,
            process_time_ms,
            extra={"trace_id": _get_trace_id(request)},
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.resolved_cors_allow_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        payload = _coerce_http_exception_payload(exc)
        payload["trace_id"] = payload.get("trace_id") or _get_trace_id(request)
        _record_api_error_event(request, status_code=exc.status_code, payload=payload)
        logger.warning(
            "Handled HTTPException",
            extra={
                "path": request.url.path,
                "method": request.method,
                "status_code": exc.status_code,
                "error_code": payload.get("error_code"),
                "trace_id": payload.get("trace_id"),
            },
        )
        return JSONResponse(status_code=exc.status_code, content=payload)

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        payload = _build_error_response_payload(
            error_code="validation_error",
            message="Request validation failed.",
            detail=exc.errors(),
            trace_id=_get_trace_id(request),
        )
        _record_api_error_event(request, status_code=422, payload=payload)
        return JSONResponse(status_code=422, content=payload)

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        error_code = _map_value_error_code(exc)
        logger.info(
            "Mapped ValueError to 400",
            extra={
                "path": request.url.path,
                "method": request.method,
                "error_code": error_code,
                "trace_id": _get_trace_id(request),
            },
        )
        payload = _build_error_response_payload(
            error_code=error_code,
            message="Invalid input.",
            detail=str(exc),
            trace_id=_get_trace_id(request),
        )
        _record_api_error_event(request, status_code=400, payload=payload)
        return JSONResponse(status_code=400, content=payload)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled exception",
            extra={"path": request.url.path, "method": request.method, "trace_id": _get_trace_id(request)},
        )
        payload = _build_error_response_payload(
            error_code="internal_server_error",
            message="An unexpected error occurred.",
            trace_id=_get_trace_id(request),
        )
        _record_api_error_event(request, status_code=500, payload=payload)
        return JSONResponse(status_code=500, content=payload)

    @app.get("/", response_model=schemas.RootResponse)
    def root():
        return schemas.RootResponse(service="radar", version="0.1.0")

    return app


app = create_app()

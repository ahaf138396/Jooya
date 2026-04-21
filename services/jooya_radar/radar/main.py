"""FastAPI application entrypoint for Radar."""
from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from radar.api import schemas
from radar.api.routes import debug, discovery, health, scheduler, sources, stats
from radar.config import Settings, get_settings
from radar.logging_config import configure_logging

logger = configure_logging()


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


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(
        title="Jooya Radar",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url="/openapi.json",
    )

    api_prefix = "/api/radar/v1"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(sources.router, prefix=api_prefix)
    app.include_router(discovery.router, prefix=api_prefix)
    app.include_router(scheduler.router, prefix=api_prefix)
    app.include_router(stats.router, prefix=api_prefix)
    app.include_router(debug.router, prefix=api_prefix)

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
        return JSONResponse(status_code=500, content=payload)

    @app.get("/", response_model=schemas.RootResponse)
    def root():
        return schemas.RootResponse(service="radar", version="0.1.0")

    return app


app = create_app()

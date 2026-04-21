"""FastAPI application entrypoint for Radar."""
from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from radar.api import schemas
from radar.api.routes import debug, discovery, health, scheduler, sources, stats
from radar.config import Settings, get_settings
from radar.logging_config import configure_logging

logger = configure_logging()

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
        start_time = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled exception during request", extra={"path": request.url.path, "method": request.method})
            raise

        process_time_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            "API request %s %s -> %s in %.2fms",
            request.method,
            request.url.path,
            response.status_code,
            process_time_ms,
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.resolved_cors_allow_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/", response_model=schemas.RootResponse)
    def root():
        return schemas.RootResponse(service="radar", version="0.1.0")

    return app


app = create_app()

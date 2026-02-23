"""FastAPI application entrypoint for Radar."""
from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from radar.api.routes import debug, discovery, health, scheduler, sources, stats
from radar.logging_config import configure_logging

logger = configure_logging()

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
    allow_origins=["*"],  # یا ["http://127.0.0.1:5173"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"service": "radar", "version": "0.1.0"}

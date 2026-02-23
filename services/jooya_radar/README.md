# Jooya Radar Service

Minimal Radar service for Jooya search engine. Implements FastAPI application with layered architecture and background workers for scheduling, robots refresh, and stats aggregation.

## Running locally

```
uvicorn radar.main:app --reload --host 0.0.0.0 --port 8000
```

## Workers

- `python -m radar.workers.scheduler_worker`
- `python -m radar.workers.robots_worker`
- `python -m radar.workers.stats_worker`

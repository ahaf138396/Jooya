"""Health check endpoints."""
from __future__ import annotations
from sqlalchemy.orm import Session
from radar.api.deps import get_db
from sqlalchemy import text
from fastapi import APIRouter, Depends, HTTPException
router = APIRouter(tags=["health"])


@router.get("/healthz")
def healthz():
    return {"status": "ok"}


@router.get("/readyz")
def readyz(session: Session = Depends(get_db)):
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return {"status": "ready"}

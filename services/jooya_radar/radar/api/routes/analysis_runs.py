"""Operator API for isolated exhibition Analysis Runs."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from radar.api.deps import get_db
from radar.domain.models import AnalysisRun
from radar.domain.services.analysis_service import (
    UnsafeURL,
    create_analysis_run,
    load_demo_run,
    run_analysis,
    serialize_run,
)

router = APIRouter(prefix="/analysis-runs", tags=["analysis-runs"])


class AnalysisRunCreate(BaseModel):
    url: Annotated[str, Field(min_length=8, max_length=2048)]


class AnalysisPageEvidence(BaseModel):
    url: str
    final_url: str | None = None
    status: str
    http_status: int | None = None
    content_type: str | None = None
    title: str | None = None
    description: str | None = None
    html_lang: str | None = None
    canonical_url: str | None = None
    meta_robots: str | None = None
    h1_count: int = 0
    word_count: int = 0
    persian_script_char_count: int = 0
    alphabetic_char_count: int = 0
    internal_link_count: int = 0
    inbound_internal_link_count: int = 0
    headings: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)
    error: str | None = None


class AnalysisRunSnapshot(BaseModel):
    pages: list[AnalysisPageEvidence] = Field(default_factory=list)
    scoring_version: str
    scores: dict[str, Any] = Field(default_factory=dict)
    coverage: dict[str, Any] = Field(default_factory=dict)
    findings: list[dict[str, Any]] = Field(default_factory=list)


class AnalysisRunRead(BaseModel):
    id: str
    original_url: str
    normalized_url: str
    root_host: str
    mode: str
    status: str
    max_pages: int
    discovered_count: int
    attempted_count: int
    successful_count: int
    failed_count: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_summary: str | None = None
    scoring_version: str
    result_snapshot: AnalysisRunSnapshot


class AnalysisRunList(BaseModel):
    items: list[AnalysisRunRead]


@router.post("", status_code=202, response_model=AnalysisRunRead)
def start_analysis_run(
    payload: AnalysisRunCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_db),
):
    try:
        run = create_analysis_run(session, payload.url)
    except UnsafeURL as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    background_tasks.add_task(run_analysis, run.id)
    return serialize_run(run)


@router.get("", response_model=AnalysisRunList)
def list_analysis_runs(
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_db),
):
    runs = session.execute(
        select(AnalysisRun).order_by(AnalysisRun.created_at.desc()).limit(limit)
    ).scalars().all()
    return {"items": [serialize_run(run) for run in runs]}


@router.get("/demo", response_model=AnalysisRunRead)
def get_demo_analysis_run():
    try:
        return load_demo_run()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="The prepared offline demo is unavailable.") from exc


@router.get("/{run_id}", response_model=AnalysisRunRead)
def get_analysis_run(run_id: str, session: Session = Depends(get_db)):
    run = session.get(AnalysisRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Analysis Run not found.")
    return serialize_run(run)

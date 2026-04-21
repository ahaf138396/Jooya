from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from radar.domain.models import ApiErrorEvent
from radar.infra.db import Base
import radar.main as radar_main


def _prepare_session_local():
    engine = create_engine(
        "sqlite+pysqlite://",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine, tables=[ApiErrorEvent.__table__])
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False), engine


def test_http_exception_is_persisted_with_sanitized_message() -> None:
    session_local, engine = _prepare_session_local()
    original_session_local = radar_main.SessionLocal
    radar_main.SessionLocal = session_local
    app = radar_main.create_app()

    @app.get("/test/error-logging")
    def error_logging_endpoint():
        raise HTTPException(
            status_code=400,
            detail={
                "error_code": "invalid_payload",
                "message": "Invalid payload for user test@example.com",
                "detail": {"token": "supersecrettokenvalue1234567890", "safe": "ok"},
            },
        )

    try:
        client = TestClient(app)
        response = client.get("/test/error-logging")
        assert response.status_code == 400

        with Session(engine) as session:
            event = session.execute(
                select(ApiErrorEvent).where(ApiErrorEvent.path == "/test/error-logging").order_by(ApiErrorEvent.id.desc())
            ).scalar_one()

        assert event.status_code == 400
        assert event.error_code == "invalid_payload"
        assert event.method == "GET"
        assert "test@example.com" not in event.message
        assert "supersecrettokenvalue1234567890" not in event.message
        assert "[REDACTED_EMAIL]" in event.message
        assert "[REDACTED]" in event.message
    finally:
        radar_main.SessionLocal = original_session_local


def test_unhandled_exception_is_persisted() -> None:
    session_local, engine = _prepare_session_local()
    original_session_local = radar_main.SessionLocal
    radar_main.SessionLocal = session_local
    app = radar_main.create_app()

    @app.get("/test/crash")
    def crash_endpoint():
        raise RuntimeError("boom")

    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/test/crash")
        assert response.status_code == 500

        with Session(engine) as session:
            event = session.execute(
                select(ApiErrorEvent).where(ApiErrorEvent.path == "/test/crash").order_by(ApiErrorEvent.id.desc())
            ).scalar_one()

        assert event.status_code == 500
        assert event.error_code == "internal_server_error"
    finally:
        radar_main.SessionLocal = original_session_local

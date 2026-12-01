"""Development bootstrap for a clean exhibition database."""
from __future__ import annotations

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from radar.config import Settings
from radar.domain import models as _models  # noqa: F401 - register ORM metadata
from radar.domain.models import User, UserRole
from radar.domain.services.auth_service import hash_password
from radar.infra.db import Base, SessionLocal, engine

logger = logging.getLogger(__name__)


def bootstrap_development_database(settings: Settings, bind: Engine = engine) -> None:
    """Create the latest Radar ORM schema and initial admin in local dev.

    This is deliberately limited to development/exhibition configurations. It
    creates missing tables without dropping or rewriting existing crawler data,
    then stamps Alembic only after the current ORM schema exists.
    """
    if settings.env.lower() not in {"dev", "development", "local"}:
        raise RuntimeError("RADAR_AUTO_BOOTSTRAP_SCHEMA is only allowed in development environments.")

    if "alembic_version" in set(inspect(bind).get_table_names()):
        return

    Base.metadata.create_all(bind=bind)

    with SessionLocal(bind=bind) as session:
        admin = session.query(User).filter(User.username == "admin").first()
        if admin is None:
            password = settings.radar_initial_admin_password or "1234"
            admin = User(
                username="admin",
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
                is_active=True,
                must_change_password=True,
            )
            session.add(admin)
            session.commit()
            if settings.radar_initial_admin_password is None:
                logger.warning(
                    "Initialized the development admin with the default password; change it at first login."
                )

    config_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    alembic_config = Config(str(config_path))
    command.stamp(alembic_config, "head")
    logger.info("Development Radar schema bootstrap completed at Alembic head.")

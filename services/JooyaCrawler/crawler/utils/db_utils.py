from typing import Optional


def to_postgres_dsn(url: Optional[str]) -> str:
    """Normalize a SQLAlchemy-style URL into a plain PostgreSQL DSN.

    The Radar service uses ``postgresql+psycopg2://`` while ``asyncpg`` expects
    ``postgresql://`` (or ``postgres://``). This helper strips the driver part
    if present and also converts ``asyncpg://`` back to ``postgresql://`` when
    needed.
    """

    if not url:
        return ""

    if url.startswith("postgresql+"):
        return "postgresql://" + url.split("://", 1)[1]
    if url.startswith("asyncpg://"):
        return "postgresql://" + url[len("asyncpg://") :]
    return url


def to_asyncpg_dsn(url: Optional[str]) -> str:
    """Convert a PostgreSQL DSN to the ``asyncpg://`` scheme for Tortoise."""

    if not url:
        return ""

    if url.startswith("postgresql+"):
        url = "postgresql://" + url.split("://", 1)[1]
    if url.startswith("postgresql://"):
        return "asyncpg://" + url[len("postgresql://") :]
    if url.startswith("postgres://"):
        return "asyncpg://" + url[len("postgres://") :]
    return url
from collections.abc import Generator
import os
import shutil
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _normalize_database_url(url: str) -> str:
    """Normalize database URLs for the configured drivers.

    - Neon may provide postgres://...; SQLAlchemy expects postgresql://...
    - Standardize Postgres URLs on psycopg v3 driver (postgresql+psycopg://).
    """
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        # Force psycopg v3 when no explicit driver is specified.
        if "+" not in url.split("://", 1)[0]:
            return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _sqlite_file_path(database_url: str) -> str | None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return None
    # sqlite:////absolute/path or sqlite:///relative/path
    path = database_url[len(prefix):]
    if database_url.startswith("sqlite:////"):
        return "/" + path.lstrip("/")
    return path


def _resolve_database_url(database_url: str) -> str:
    database_url = _normalize_database_url(database_url)
    db_path = _sqlite_file_path(database_url)
    if db_path is None:
        return database_url

    # Vercel serverless functions run on a read-only filesystem except /tmp.
    # Copy the bundled SQLite DB to /tmp so runtime reads/writes (and startup
    # seed checks) work without modifying the deployment bundle.
    # NOTE: This is a serverless SQLite fallback only; production should use
    # a persistent external DATABASE_URL (e.g. Neon Postgres).
    if os.environ.get("VERCEL"):
        source = Path(db_path)
        if not source.is_absolute():
            source = Path.cwd() / source
        tmp_path = Path("/tmp") / source.name
        if not tmp_path.exists() and source.exists():
            shutil.copy2(source, tmp_path)
        return f"sqlite:///{tmp_path.as_posix()}"

    return database_url


def _engine_kwargs(database_url: str) -> dict:
    # SQLite needs check_same_thread disabled for FastAPI's threaded usage.
    if database_url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    # Serverless-friendly defaults (Vercel + Neon): validate stale connections
    # and keep a modest pool to avoid exhausting Postgres connections.
    return {"pool_pre_ping": True, "pool_recycle": 300, "pool_size": 5, "max_overflow": 0}


DATABASE_URL = _resolve_database_url(settings.database_url)
engine = create_engine(DATABASE_URL, **_engine_kwargs(DATABASE_URL))
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a transactional database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
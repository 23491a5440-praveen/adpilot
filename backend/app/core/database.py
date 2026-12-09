"""SQLAlchemy 2.0 database engine, session management, and connectivity checks."""

from collections.abc import Generator
from pathlib import Path
import re

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.0 ORM models (used starting in Stage 2)."""


_VALID_DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _configure_sqlite_if_needed(db_url: str) -> dict:
    """Ensure SQLite parent directory exists and return thread-safe connect_args."""
    if not db_url.startswith("sqlite"):
        return {"timeout": 3} if db_url.startswith("mssql+") else {}

    parsed = make_url(db_url)
    db_path = parsed.database
    if db_path and db_path != ":memory:" and not db_path.startswith("file::memory:"):
        Path(db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    return {"check_same_thread": False}


def get_engine() -> Engine:
    """Create or return the cached SQLAlchemy Engine."""
    global _engine, _session_factory
    if _engine is None:
        settings = get_settings()
        db_url = settings.build_mssql_url()
        connect_args = _configure_sqlite_if_needed(db_url)
        _engine = create_engine(
            db_url,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        if db_url.startswith("sqlite"):
            @event.listens_for(_engine, "connect")
            def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the configured SQLAlchemy Session factory."""
    if _session_factory is None:
        get_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session per request."""
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    finally:
        db.close()


def ensure_database_exists() -> None:
    """Create the configured SQL Server database if it does not exist yet.

    This creates only the empty target database (no business tables) so a fresh
    SQL Server Docker container is ready for health checks and Stage 2 migrations.
    Errors are intentionally ignored here because the /health endpoint reports
    unavailability cleanly without crashing app startup.
    """
    settings = get_settings()
    if settings.DATABASE_URL or not settings.is_database_configured:
        return

    db_name = settings.MSSQL_DATABASE
    if db_name.lower() == "master" or not _VALID_DB_NAME_RE.match(db_name):
        return

    master_url = settings.build_mssql_url(database_name="master")
    master_engine = create_engine(
        master_url,
        isolation_level="AUTOCOMMIT",
        connect_args={"timeout": 3},
    )
    try:
        with master_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT DB_ID(:db_name)"),
                {"db_name": db_name},
            ).scalar()
            if exists is None:
                conn.execute(text(f"CREATE DATABASE [{db_name}]"))
    except Exception:
        # Startup should stay resilient; /api/v1/health reports connection state.
        pass
    finally:
        master_engine.dispose()


def check_database_connection() -> tuple[bool, str]:
    """Verify whether the backend can connect to the configured database.

    Returns:
        A tuple of (is_connected, detail_message).
    """
    settings = get_settings()
    if not settings.is_database_configured:
        return (
            False,
            "Database credentials are not configured. Set MSSQL_AUTH_MODE=windows or MSSQL_PASSWORD in .env.",
        )

    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        if settings.DATABASE_URL:
            return True, f"Connected via configured DATABASE_URL ({engine.dialect.name})."
        return True, f"Connected to {settings.MSSQL_DATABASE} on {settings.server_target}."
    except SQLAlchemyError as exc:
        # Expose only the first line of the driver error so secrets are never leaked.
        summary = str(exc).splitlines()[0] if str(exc) else "SQLAlchemy connection failed."
        return False, f"Database connection unavailable: {summary}"
    except Exception as exc:
        summary = str(exc).splitlines()[0] if str(exc) else "Unexpected database error."
        return False, f"Database connection unavailable: {summary}"

"""Tests for Stage 1 FastAPI health endpoint and secure configuration."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app


client = TestClient(app)


def test_root_endpoint_returns_service_info():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "AdPilot API is running."
    assert data["health_endpoint"] == "/api/v1/health"


def test_health_endpoint_reports_connected_database(monkeypatch):
    monkeypatch.setattr(
        "app.routers.health.check_database_connection",
        lambda: (True, "Connected to AdPilotDB on sqlserver:1433."),
    )

    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["api_status"] == "running"
    assert data["database_status"] == "connected"
    assert "Connected to AdPilotDB" in data["database_detail"]


def test_health_endpoint_reports_unavailable_database(monkeypatch):
    monkeypatch.setattr(
        "app.routers.health.check_database_connection",
        lambda: (False, "Database connection unavailable: connection refused."),
    )

    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["api_status"] == "running"
    assert data["database_status"] == "unavailable"
    assert "unavailable" in data["database_detail"].lower()


def test_settings_url_encodes_special_password_characters():
    settings = Settings(
        _env_file=None,
        DATABASE_URL=None,
        MSSQL_USER="sa",
        MSSQL_SA_PASSWORD="P@ss:word/123!",
        MSSQL_HOST="localhost",
        MSSQL_PORT=1433,
        MSSQL_DATABASE="AdPilotDB",
        MSSQL_DRIVER="ODBC Driver 18 for SQL Server",
    )
    url = settings.build_mssql_url()
    assert "mssql+pyodbc://" in url
    assert "P%40ss%3Aword%2F123%21" in url
    assert "ODBC+Driver+18+for+SQL+Server" in url


def test_check_database_connection_reports_sqlite_override_honestly(tmp_path, monkeypatch):
    from app.core import database as db_mod
    from app.core.config import get_settings

    def _reset_engine():
        if db_mod._engine is not None:
            db_mod._engine.dispose()
        db_mod._engine = None
        db_mod._session_factory = None

    db_file = tmp_path / "health_check.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    _reset_engine()
    try:
        connected, detail = db_mod.check_database_connection()
        assert connected is True
        assert "sqlite" in detail.lower()
        assert "SQLEXPRESS" not in detail
    finally:
        _reset_engine()
        get_settings.cache_clear()


def test_sqlite_engine_enables_foreign_keys_and_503_preserves_cors(tmp_path, monkeypatch):
    from sqlalchemy import text
    from sqlalchemy.exc import SQLAlchemyError

    from app.core import database as db_mod
    from app.core.config import get_settings

    def _reset_engine():
        if db_mod._engine is not None:
            db_mod._engine.dispose()
        db_mod._engine = None
        db_mod._session_factory = None

    db_file = tmp_path / "fk_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    _reset_engine()
    try:
        engine = db_mod.get_engine()
        with engine.connect() as conn:
            fk_enabled = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_enabled == 1

        def _broken_db():
            raise SQLAlchemyError("simulated driver failure")
            yield  # pragma: no cover

        app.dependency_overrides[db_mod.get_db] = _broken_db
        cors_client = TestClient(app, raise_server_exceptions=False)
        res = cors_client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "user@adpilot.local", "password": "Password123"},
        )
        assert res.status_code == 503
        assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert "unavailable" in res.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()
        _reset_engine()
        get_settings.cache_clear()

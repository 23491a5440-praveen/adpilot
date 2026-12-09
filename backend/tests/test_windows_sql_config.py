"""Tests for Windows-native SQL Server Express connection configuration."""

from app.core.config import Settings
from app.db import check_connection


def test_windows_auth_named_instance_url_omits_port_and_password():
    settings = Settings(
        _env_file=None,
        DATABASE_URL=None,
        MSSQL_HOST=r"localhost\SQLEXPRESS",
        MSSQL_PORT=1433,
        MSSQL_DATABASE="AdPilotDB",
        MSSQL_AUTH_MODE="windows",
        MSSQL_DRIVER="ODBC Driver 18 for SQL Server",
        MSSQL_TRUST_SERVER_CERTIFICATE="yes",
    )

    assert settings.is_database_configured is True
    assert settings.server_target == r"localhost\SQLEXPRESS"

    url = settings.build_mssql_url()
    assert url.startswith("mssql+pyodbc://localhost\\SQLEXPRESS/AdPilotDB?")
    assert ":1433" not in url
    assert "Trusted_Connection=yes" in url
    assert "TrustServerCertificate=yes" in url
    assert "ODBC+Driver+18+for+SQL+Server" in url


def test_sql_auth_supports_mssql_password_and_host_port():
    settings = Settings(
        _env_file=None,
        DATABASE_URL=None,
        MSSQL_HOST="localhost",
        MSSQL_PORT=1433,
        MSSQL_DATABASE="AdPilotDB",
        MSSQL_AUTH_MODE="sql",
        MSSQL_USER="adpilot_user",
        MSSQL_PASSWORD="Strong#Pass123",
        MSSQL_DRIVER="ODBC Driver 18 for SQL Server",
    )

    assert settings.is_database_configured is True
    url = settings.build_mssql_url()
    assert "adpilot_user:Strong%23Pass123@localhost:1433/AdPilotDB" in url
    assert "Trusted_Connection=yes" not in url


def test_legacy_sql_server_driver_omits_trust_server_certificate():
    settings = Settings(
        _env_file=None,
        DATABASE_URL=None,
        MSSQL_HOST=r"localhost\SQLEXPRESS",
        MSSQL_DATABASE="AdPilotDB",
        MSSQL_AUTH_MODE="windows",
        MSSQL_DRIVER="SQL Server",
    )

    url = settings.build_mssql_url()
    assert "driver=SQL+Server" in url
    assert "TrustServerCertificate" not in url


def test_sql_auth_without_password_reports_not_configured():
    settings = Settings(
        MSSQL_HOST=r"localhost\SQLEXPRESS",
        MSSQL_DATABASE="AdPilotDB",
        MSSQL_AUTH_MODE="sql",
        MSSQL_PASSWORD="",
        MSSQL_SA_PASSWORD="",
        DATABASE_URL=None,
    )

    assert settings.is_database_configured is False


def test_check_connection_cli_returns_nonzero_when_unavailable(monkeypatch, capsys):
    monkeypatch.setattr(
        check_connection,
        "check_database_connection",
        lambda: (False, "Database connection unavailable: SQL Server Express offline."),
    )

    exit_code = check_connection.main()
    captured = capsys.readouterr()

    assert exit_code == 1
    assert "UNAVAILABLE" in captured.out
    assert "SQL Server Express offline" in captured.out

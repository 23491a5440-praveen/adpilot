"""Application configuration loaded securely from environment variables."""

from functools import lru_cache
from pathlib import Path
import secrets
from typing import Literal
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings for AdPilot backend.

    Values are read from environment variables or a local `.env` file.
    Supports Windows-native SQL Server Express using either Windows
    Authentication (`MSSQL_AUTH_MODE=windows`) or SQL Server login
    (`MSSQL_AUTH_MODE=sql`). Secrets must never be hardcoded here.
    """

    APP_NAME: str = "AdPilot API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    # Comma-separated list of allowed frontend origins for CORS
    BACKEND_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Authentication & JWT settings (provide AUTH_SECRET_KEY in .env)
    AUTH_SECRET_KEY: str = ""
    AUTH_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Password Recovery, Rate Limiting & SMTP Email Settings
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 15
    PASSWORD_RESET_RATE_LIMIT_MAX: int = 5
    PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS: int = 900
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    DEV_RETURN_RESET_LINK: bool = False

    # Windows-native Microsoft SQL Server Express settings
    MSSQL_HOST: str = r"localhost\SQLEXPRESS"
    MSSQL_PORT: int | None = None
    MSSQL_DATABASE: str = "AdPilotDB"
    MSSQL_AUTH_MODE: Literal["windows", "sql"] = "sql"
    MSSQL_USER: str = "sa"
    MSSQL_PASSWORD: str = ""
    # Backward-compatible alias if MSSQL_SA_PASSWORD is set in .env
    MSSQL_SA_PASSWORD: str = ""
    MSSQL_DRIVER: str = "ODBC Driver 18 for SQL Server"
    MSSQL_TRUST_SERVER_CERTIFICATE: str = "yes"

    # Optional explicit SQLAlchemy URL override (for advanced setups or testing)
    DATABASE_URL: str | None = None

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [
            origin.strip()
            for origin in self.BACKEND_CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def effective_auth_secret(self) -> str:
        """Return configured JWT signing key or a process-local ephemeral key in dev/test."""
        if self.AUTH_SECRET_KEY:
            return self.AUTH_SECRET_KEY
        if self.APP_ENV.lower() == "production":
            raise RuntimeError("AUTH_SECRET_KEY must be configured in production.")
        if not hasattr(self, "_ephemeral_auth_secret"):
            object.__setattr__(self, "_ephemeral_auth_secret", secrets.token_urlsafe(48))
        return self._ephemeral_auth_secret

    @property
    def is_smtp_configured(self) -> bool:
        """Return True when minimum SMTP server host and sender address are configured."""
        return bool(self.SMTP_HOST.strip() and self.SMTP_FROM_EMAIL.strip())

    @property
    def allow_dev_reset_link(self) -> bool:
        """Development-only opt-in for returning reset link when SMTP is unconfigured.

        Forcibly disabled whenever APP_ENV is production.
        """
        return self.APP_ENV.lower() != "production" and bool(self.DEV_RETURN_RESET_LINK)

    @property
    def effective_password(self) -> str:
        """Return configured SQL password without hardcoding any secret."""
        return self.MSSQL_PASSWORD or self.MSSQL_SA_PASSWORD

    @property
    def is_database_configured(self) -> bool:
        """Return True when DB URL, Windows Auth, or SQL credentials are set."""
        if self.DATABASE_URL:
            return True
        if self.MSSQL_AUTH_MODE == "windows":
            return bool(self.MSSQL_HOST and self.MSSQL_DATABASE)
        return bool(self.effective_password)

    @property
    def server_target(self) -> str:
        """Format SQL Server host/instance/port for pyodbc URLs.

        Named instances such as `localhost\\SQLEXPRESS` must not include `:port`.
        """
        if "\\" in self.MSSQL_HOST or self.MSSQL_PORT is None:
            return self.MSSQL_HOST
        return f"{self.MSSQL_HOST}:{self.MSSQL_PORT}"

    def build_mssql_url(self, database_name: str | None = None) -> str:
        """Construct a Windows-compatible SQLAlchemy database URL."""
        if self.DATABASE_URL and database_name is None:
            if self.DATABASE_URL.startswith("sqlite:///./"):
                rel_part = self.DATABASE_URL[len("sqlite:///./") :]
                backend_root = Path(__file__).resolve().parents[2]
                abs_sqlite = (backend_root / rel_part).resolve()
                return f"sqlite:///{abs_sqlite.as_posix()}"
            return self.DATABASE_URL

        target_db = database_name or self.MSSQL_DATABASE
        encoded_driver = quote_plus(self.MSSQL_DRIVER)
        query_params = [f"driver={encoded_driver}"]

        # ODBC Driver 17/18 support TrustServerCertificate; legacy "SQL Server" rejects it.
        if "ODBC Driver" in self.MSSQL_DRIVER:
            trust_cert = quote_plus(self.MSSQL_TRUST_SERVER_CERTIFICATE)
            query_params.append(f"TrustServerCertificate={trust_cert}")

        if self.MSSQL_AUTH_MODE == "windows":
            query_params.append("Trusted_Connection=yes")
            auth_prefix = ""
        else:
            encoded_user = quote_plus(self.MSSQL_USER)
            encoded_password = quote_plus(self.effective_password)
            auth_prefix = f"{encoded_user}:{encoded_password}@"

        query_string = "&".join(query_params)
        return (
            f"mssql+pyodbc://{auth_prefix}{self.server_target}"
            f"/{quote_plus(target_db)}?{query_string}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so env files are read once."""
    return Settings()

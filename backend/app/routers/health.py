"""Health check endpoint reporting API and SQL Server status."""

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import check_database_connection

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check API and database health")
def get_health_status() -> dict[str, str]:
    """Return distinct statuses for the FastAPI service and SQL Server database."""
    settings = get_settings()
    db_connected, db_detail = check_database_connection()

    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "api_status": "running",
        "database_status": "connected" if db_connected else "unavailable",
        "database_detail": db_detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

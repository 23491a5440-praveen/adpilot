"""CLI utility to test Windows-native SQL Server Express connectivity.

Run from backend/:
    python -m app.db.check_connection
"""

import sys

import pyodbc

from app.core.config import get_settings
from app.core.database import check_database_connection


def main() -> int:
    """Print configured database connectivity details (SQLite override or SQL Server Express)."""
    settings = get_settings()

    if settings.DATABASE_URL:
        print("AdPilot Database Connectivity Check (DATABASE_URL Override)")
        print(f"- Active URL    : {settings.build_mssql_url().split('@')[-1]}")
    else:
        drivers = pyodbc.drivers()
        print("AdPilot Windows SQL Server Connectivity Check")
        print(f"- Target Server : {settings.server_target}")
        print(f"- Database      : {settings.MSSQL_DATABASE}")
        print(f"- Auth Mode     : {settings.MSSQL_AUTH_MODE}")
        print(f"- Target Driver : {settings.MSSQL_DRIVER}")
        print(f"- Local Drivers : {drivers}")

        if settings.MSSQL_DRIVER not in drivers:
            print(
                f"WARNING: Configured driver '{settings.MSSQL_DRIVER}' was not found "
                "in installed Windows ODBC drivers."
            )

    connected, detail = check_database_connection()
    print(f"- Status        : {'CONNECTED' if connected else 'UNAVAILABLE'}")
    print(f"- Detail        : {detail}")
    return 0 if connected else 1


if __name__ == "__main__":
    sys.exit(main())

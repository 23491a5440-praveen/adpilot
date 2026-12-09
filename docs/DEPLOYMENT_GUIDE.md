# AdPilot Deployment Preparation Guide

This guide prepares AdPilot for production deployment without tying the project to any external hosting vendor or paid service. No external deployment has been executed in this stage.

---

## 1. Frontend Deployment Preparation (`frontend/`)

### Build Command & Output
From `frontend/` in Windows PowerShell 5.1:

```powershell
$env:VITE_API_BASE_URL = "https://api.your-domain.com/api/v1"
npm run build
```

- **Build Output Directory**: `frontend/dist/` (`index.html`, `favicon.svg`, `assets/*.css`, `assets/*.js`).
- **API Base URL**: Configured at build time via `VITE_API_BASE_URL` (defaults to `http://localhost:8000/api/v1` in [api/client.js](../frontend/src/api/client.js)).

### SPA Routing Fallback Requirement
AdPilot uses Vue Router HTML5 history mode (`createWebHistory()`). Your static web server or reverse proxy **must** serve `index.html` for unknown non-file paths so refreshing `/campaigns`, `/analytics`, `/settings`, or `/login` succeeds.

An example Nginx rule is included in [frontend/nginx.conf](../frontend/nginx.conf):
```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```
Equivalent rewrite rules apply for IIS URL Rewrite, Caddy (`try_files {path} /index.html`), or Apache (`FallbackResource /index.html`).

---

## 2. Backend Deployment Preparation (`backend/`)

### Required Environment Variables
Copy `.env.example` to `.env` (or configure host environment variables):

| Variable | Description | Production Guidance |
|---|---|---|
| `APP_NAME` | Service name shown in `/api/v1/health` and OpenAPI docs | Default: `AdPilot API` |
| `APP_ENV` | Environment mode (`development` or `production`) | Set `APP_ENV=production` |
| `API_V1_PREFIX` | REST API base path | Default: `/api/v1` |
| `BACKEND_CORS_ORIGINS` | Comma-separated allowed frontend origins | Set to exact production HTTPS origin(s), e.g. `https://app.your-domain.com` |
| `AUTH_SECRET_KEY` | HS256 JWT signing secret | **Mandatory when `APP_ENV=production`** (`>= 32` random bytes) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT session lifetime in minutes | Default: `60` |
| `DATABASE_URL` | Optional SQLAlchemy URL override (used for SQLite local dev) | Omit for SQL Server Express, or set explicit DB URL |

Generate a cryptographically random `AUTH_SECRET_KEY` in PowerShell:

```powershell
.\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Migrations & Platform Seed
Before starting the production ASGI server:

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

If deploying to an empty database without sample user data, ensure `advertising_platforms` (`google_ads`, `instagram`, `youtube`) rows exist before users create campaigns.

### Production ASGI Server Command
Run FastAPI without `--reload`:

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

*(Note: Place Uvicorn behind a TLS-terminating reverse proxy in production.)*

### Health Check Endpoint
Configure load balancers or uptime monitors against:
- `GET /api/v1/health` -> returns `api_status: "running"` and `database_status: "connected"` (or `"unavailable"`).

---

## 3. Database Configuration: SQLite vs. Microsoft SQL Server

### Local Development (SQLite)
For lightweight Windows local development without database server installation:
```ini
DATABASE_URL=sqlite:///./data/adpilot_dev.db
```
SQLite is ideal for single-process local development and automated tests. For multi-worker production concurrency, prefer Microsoft SQL Server or another server-based RDBMS.

### Production Target (Microsoft SQL Server / Express)
1. **Prerequisites on Windows Host**:
   - Install **Microsoft SQL Server** or **Microsoft SQL Server Express**.
   - Install **Microsoft ODBC Driver 18 for SQL Server** (`winget install Microsoft.msodbcsql.18`).
2. **Environment Configuration** (omit `DATABASE_URL` so `Settings.build_mssql_url()` builds the `mssql+pyodbc://` URL):
   - `MSSQL_HOST`: e.g., `localhost\SQLEXPRESS` (leave `MSSQL_PORT` unset for named instances) or `db-host` with `MSSQL_PORT=1433`.
   - `MSSQL_DATABASE`: e.g., `AdPilotDB`
   - `MSSQL_AUTH_MODE`: `windows` (uses `Trusted_Connection=yes`) or `sql` (uses `MSSQL_USER` + strong `MSSQL_PASSWORD`).
   - `MSSQL_DRIVER`: `ODBC Driver 18 for SQL Server`
   - `MSSQL_TRUST_SERVER_CERTIFICATE`: `yes` for self-signed dev certs, `no` with trusted CA certificates in production.
3. **Connectivity & Migration Verification**:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.db.check_connection
   .\.venv\Scripts\alembic.exe upgrade head
   ```

> **Verification Disclaimer:** SQL Server connection URL building and offline T-SQL DDL generation have been verified in unit tests (`tests/test_windows_sql_config.py`), while live database execution during Stages 6–7 ran against SQLite. Always test `check_connection` and `alembic upgrade head` against your target SQL Server instance before go-live.

---

## 4. Settings Storage Consideration

Per-user display preferences and alert thresholds currently persist in `backend/data/app_settings.json`. Ensure the backend process has write permission to `backend/data/` and include this directory in backups (or migrate settings into a database table before multi-instance horizontal scaling).

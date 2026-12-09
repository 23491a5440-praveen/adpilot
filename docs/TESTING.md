# AdPilot Testing Guide

This guide documents all automated and integration checks available in the AdPilot repository.

---

## 1. Backend Test Suite (Pytest + HTTPX)

Run from `backend/` in Windows PowerShell 5.1:

```powershell
.\.venv\Scripts\pytest.exe -v
```

### Coverage Breakdown (9 Test Files, 64 Tests)

| Test File | Scope Covered |
|---|---|
| `tests/test_health.py` | Root endpoint, `/api/v1/health` connected & unavailable DB states, SQLite pragma & CORS 503 handling |
| `tests/test_windows_sql_config.py` | Windows Auth & SQL Auth `mssql+pyodbc://` URL generation, password encoding, driver fallback, `check_connection` CLI |
| `tests/test_database_models_and_seeder.py` | Alembic migration creation, SQLAlchemy relationships, cascade deletes, CHECK constraints, idempotent seeder |
| `tests/test_auth_and_isolation.py` | Registration validation, Argon2id hashing, duplicate conflict (`409`), login, expired/revoked JWT (`401`), strict multi-user isolation |
| `tests/test_password_recovery.py` | Forgot/reset password flow, SHA-256 token hashing, generic non-enumerating response, single-use/expired/invalid tokens, session invalidation, rate limiting, SMTP error & production guard |
| `tests/test_campaigns_api.py` | Campaign CRUD (`POST`/`GET`/`PUT`/`DELETE`), pagination, search/filters, invalid budgets/dates (`422`), Swagger/OpenAPI schema |
| `tests/test_analytics_api.py` | KPI math, zero-division guards, missing-revenue ROAS `"Unavailable"`, date/platform filters, budget summary & overspend |
| `tests/test_optimizer_and_alerts.py` | `0–100` performance score, total budget cap safety, non-mutation of DB budgets, 7 alert rules, duplicate prevention, mark read |
| `tests/test_reports_and_settings.py` | JSON summary reports, RFC-4180 CSV escaping & `Content-Disposition` CORS header, settings persistence/validation, platform toggles |

> **Database Test Scope:** All backend Pytest tests execute against isolated temporary SQLite databases. Microsoft SQL Server connection strings and offline T-SQL DDL are verified cleanly via unit tests without requiring a live SQL Server instance.

---

## 2. Frontend Test Suite (Vitest + Vue Test Utils + jsdom)

Run from `frontend/` in Windows PowerShell 5.1:

```powershell
npm test
```

### Coverage Breakdown (8 Test Files, 27 Tests)

| Test File | Scope Covered |
|---|---|
| `tests/auth.spec.js` | `LoginView` (incl. Forgot Password link), `ForgotPasswordView`, `ResetPasswordView`, `RegisterView`, `AdPilotLogo`, router guards/fallback, `401` interceptor, `AppTopbar`, `AppSidebar` |
| `tests/dashboard.spec.js` | `DashboardView` loading/error states, live analytics KPIs/tables/alerts, empty-state separation + `Summer Product Promotion – Demo` (`DEMO DATA`) |
| `tests/campaigns.spec.js` | `CampaignsView` listing, search, pagination, create/edit/delete modals, validation & API retry |
| `tests/analytics.spec.js` | `AnalyticsView` filters, calculated metrics, ROAS unavailable copy, overspend summary |
| `tests/optimizer.spec.js` | `OptimizerView` allocation summary, recommendation list, budget safety notice, single-campaign inspector |
| `tests/alerts.spec.js` | `AlertsView` listing, severity filtering, evaluation trigger, read/unread toggle |
| `tests/reports.spec.js` | `ReportsView` campaign/platform/spending tables, filters, authenticated Blob CSV download |
| `tests/settings.spec.js` | `SettingsView` preference loading, warning `<` critical threshold validation, saving, platform status toggle |

---

## 3. Production Build Verification

From `frontend/`:

```powershell
npm run build
```

Confirms Vite bundles all Vue components, CSS design tokens, Chart.js assets, and `public/favicon.svg` cleanly into `frontend/dist/`.

---

## 4. Known Testing Limitations

- **GUI Browser Visual Testing**: Automated frontend tests run inside `jsdom` (with HTMLCanvas 2D `getContext` unimplemented natively in `jsdom`). Live interactive Chromium/Edge DevTools testing and visual responsive inspection should be performed manually after starting FastAPI (`uvicorn`) and Vite (`npm run dev`).
- **Live SQL Server Execution**: Live ODBC connections against Microsoft SQL Server Express must be validated against an installed SQL Server Express instance using `python -m app.db.check_connection` and `alembic upgrade head`.

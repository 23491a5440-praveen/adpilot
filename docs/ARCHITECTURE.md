# AdPilot System Architecture

This document describes the actual implemented architecture of **AdPilot – AI-Powered Advertising Campaign Management & Budget Optimizer**.

---

## 1. High-Level Architecture

AdPilot follows a separated **Single-Page Application (SPA) + REST API** architecture:

```text
+-------------------------------------------------------------------+
|                   Frontend: Vue 3 + Vite SPA                      |
|  - Vue Router (public auth guards + catch-all redirect)           |
|  - authStore (localStorage JWT + user profile + 401 handler)      |
|  - api/client.js (fetch wrapper + Bearer injection + error parse) |
|  - Views: Login, Register, Dashboard, Campaigns, Analytics,       |
|           Optimizer, Reports, Alerts, Settings                    |
|  - Chart.js (vue-chartjs) + DemoCampaignPreview (static demoData) |
+---------------------------------+---------------------------------+
                                  | HTTPS / HTTP JSON & text/csv
                                  | Authorization: Bearer <JWT>
                                  v
+-------------------------------------------------------------------+
|                   Backend: FastAPI (/api/v1)                      |
|  - main.py (CORSMiddleware + Expose Content-Disposition +         |
|             401/404/409/422/503/500 exception handlers)           |
|  - Routers -> Security Dependency (get_current_user)              |
|  - Services (analytics_calculator, optimizer, alerts, reports,    |
|              campaigns, auth, settings_service)                   |
|  - Repositories (SQLAlchemy 2.0 user-scoped queries)              |
+------------------+--------------------------------+---------------+
                   |                                |
                   v                                v
+----------------------------------+  +-----------------------------+
|  SQLAlchemy 2.0 + Alembic DB     |  | backend/data/app_settings   |
|  - Dev (active): SQLite          |  |   .json (per-user prefs &   |
|  - Prod target: MS SQL Server    |  |   alert thresholds)         |
|    via pyodbc + ODBC Driver 18   |  |                             |
+----------------------------------+  +-----------------------------+
```

---

## 2. Frontend Architecture (`frontend/src/`)

- **Entry & Root Shell**: [main.js](../frontend/src/main.js) loads [styles/main.css](../frontend/src/styles/main.css), attaches Vue Router, and mounts [App.vue](../frontend/src/App.vue).
- **Layout Switching**: [App.vue](../frontend/src/App.vue) switches cleanly between public routes (`LoginView`, `RegisterView` inside `AuthSplitLayout.vue`) and authenticated workspace routes wrapped in `MainLayout.vue` (`AppSidebar.vue` + `AppTopbar.vue`).
- **Session & Preference Synchronization**: On startup and auth transitions, `App.vue` calls `GET /api/v1/auth/me` and `GET /api/v1/settings`, applying the user's display currency (`INR`, `USD`, `EUR`, `GBP`) and date format to reactive `displayPreferences` in [utils/formatters.js](../frontend/src/utils/formatters.js).
- **Routing & Guards ([router/index.js](../frontend/src/router/index.js))**:
  - Public guest-only routes: `/login`, `/register` (redirect authenticated users to `/`).
  - Protected routes: `/`, `/campaigns`, `/analytics`, `/optimizer`, `/reports`, `/alerts`, `/settings` (redirect unauthenticated users to `/login?redirect=...`).
  - Catch-all route (`/:pathMatch(.*)*`): redirects cleanly based on `authStore.isAuthenticated.value`.
- **Brand Identity & Design System**: Uses a solid palette (`#FFFFFF`, `#172554`, `#2563EB`, `#F3F4F6`, `#111827`), geometric **A** vector mark in [AdPilotLogo.vue](../frontend/src/components/common/AdPilotLogo.vue), and matching [favicon.svg](../frontend/public/favicon.svg).

---

## 3. Backend Layered Architecture (`backend/app/`)

### 3.1 Configuration & Database Layer (`app/core/`)
- `config.py`: Uses `pydantic_settings.BaseSettings` reading `.env` / `../.env`. Resolves either explicit `DATABASE_URL` (supporting relative SQLite paths like `sqlite:///./data/adpilot_dev.db`) or builds a Windows `mssql+pyodbc://` connection string.
- `database.py`: Maintains a lazy cached SQLAlchemy `Engine` with `pool_pre_ping=True`, enables `PRAGMA foreign_keys=ON` for SQLite connections, and provides `get_db()` and `check_database_connection()`.
- `security.py`: Implements Argon2id hashing (`pwdlib[argon2]`), HS256 JWT creation/decoding (`PyJWT`), and `get_current_user` / `get_current_token_payload` dependencies checking token signature, expiration, `revoked_tokens`, and `User.is_active`.

### 3.2 Routers (`app/routers/`)
9 modular routers mounted under `settings.API_V1_PREFIX` (`/api/v1`):
- `health.py`, `auth.py`, `campaigns.py`, `analytics.py`, `optimizer.py`, `alerts.py`, `reports.py`, `settings.py`, `platforms.py`.

### 3.3 Services (`app/services/`)
- `auth_service.py`: Registration conflict check (`409`), credential verification (`401`), JWT issuance, and `jti` revocation on logout.
- `campaign_service.py`: Validates active platform existence and enforces `daily_budget <= total_budget` and `end_date >= start_date` across partial updates.
- `analytics_calculator.py` & `analytics_service.py`: Pure `Decimal` metric calculations (`CTR`, `CPC`, `CPA`, `Conversion Rate`, `Budget Utilization %`, `Remaining Budget`, honest `ROAS` returning `None` when `revenue <= 0` or `spend <= 0`).
- `optimizer_service.py`: Deterministic `0–100` campaign scoring (CTR `0–25`, Conv Rate/CPA `0–35`, ROAS/CPC `0–25`, Pacing `0–15`) recommending `increase`, `decrease`, `maintain`, or `insufficient_data` within existing total budget (`within_total_budget_cap`). Never writes to `campaigns.total_budget`.
- `alert_service.py`: Idempotently evaluates 7 alert conditions (`no_performance_data`, `budget_exhausted`, `overspend`, `high_spend_low_conversions`, `low_ctr`, `high_cpa`, `ending_soon`) against the user's saved thresholds without creating duplicate `(campaign_id, alert_type)` alerts.
- `reports_service.py`: Builds JSON summaries and RFC-4180 CSV exports (`csv.writer`) for campaigns, platforms, and spending.
- `settings_service.py`: Persists preferences and alert thresholds per `user_<id>` inside `backend/data/app_settings.json`.

### 3.4 Repositories (`app/repositories/`)
Encapsulates parameterized SQLAlchemy 2.0 queries (`auth_repository`, `campaign_repository`, `analytics_repository`, `alert_repository`, `platform_repository`), scoping campaigns, metrics, alerts, and analytics joins strictly to `user_id`.

---

## 4. Separation Between Real Campaigns and Demo Campaign Preview

AdPilot enforces strict boundary isolation between live database records and illustrative demo previews:

- Real user campaigns live in SQLite / SQL Server via `campaigns` and `campaign_performance_metrics`.
- The illustrative sample campaign (`Summer Product Promotion – Demo`, Google Ads, `₹50,000` budget, `₹32,000` spent, `120,000` impressions, `4,800` clicks, `240` conversions, `4%` CTR, `₹6.67` CPC, `5%` CVR, `3.2x` ROAS) is stored read-only in [frontend/src/data/demoData.js](../frontend/src/data/demoData.js) and rendered by [DemoCampaignPreview.vue](../frontend/src/components/dashboard/DemoCampaignPreview.vue).
- [DashboardView.vue](../frontend/src/views/DashboardView.vue) renders `DemoCampaignPreview` **only** when `overview.total_campaigns === 0` and no filter is active, right below an explicit `"No real campaigns yet"` empty state. When `overview.total_campaigns > 0` or when an API error occurs, `DemoCampaignPreview` is never mounted.

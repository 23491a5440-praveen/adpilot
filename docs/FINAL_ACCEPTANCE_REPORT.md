# AdPilot – Final Acceptance & Handover Report (Stage 8)

**Project:** AdPilot – AI-Powered Advertising Campaign Management & Budget Optimizer  
**Acceptance Review Date:** 2026-12-07  
**Overall Acceptance Status:** **CONDITIONAL PASS**  
*(All backend, API, multi-user isolation, SQLite persistence, restart survival, Vitest, Pytest, and Vite production build gates **PASSED**. Conditional status reflects two environment boundaries: automated GUI browser DevTools inspection was not available in this session, and live Microsoft SQL Server Express execution has not been tested against a live SQL Server instance on this workstation.)*

---

## 1. Feature Acceptance Matrix

| Feature Area | Expected Behavior | Actual Behavior & Verification | Status |
|---|---|---|---|
| **Auth & Session Handling** | Argon2id registration, login JWT (`HS256`), `/auth/me`, logout revokes `jti` (`revoked_tokens`), `401` on revoked/expired/missing tokens | Verified in isolated live `uvicorn` E2E (`201`, `200`, `401`), SQLite DB hash check (`$argon2id$`), `test_auth_and_isolation.py`, and `tests/auth.spec.js` | **PASS** |
| **Dashboard KPI Cards** | Displays live portfolio & efficiency KPIs when real campaigns exist; shows loading & honest error states | Verified via `DashboardView.vue`, live `GET /api/v1/analytics/*`, and `tests/dashboard.spec.js` | **PASS** |
| **Demo Campaign Separation** | Shows clearly labelled `Summer Product Promotion – Demo` (`DEMO DATA`) with 4 Chart.js graphs only when `total_campaigns === 0`; never saved to DB or mixed into real metrics | Verified in `DashboardView.vue`, `DemoCampaignPreview.vue`, `demoData.js`, `tests/dashboard.spec.js`, and live E2E (`total_campaigns == 0` -> `1` without demo contamination) | **PASS** |
| **Campaign Management (CRUD)** | Create, list (paginated), search, filter by platform/status, edit, and delete with cross-field validation (`daily_budget <= total_budget`, `end_date >= start_date`) | Verified live across `POST`/`GET`/`PUT`/`DELETE` (`201`/`200`/`204`/`404`/`422`), `test_campaigns_api.py`, and `tests/campaigns.spec.js` | **PASS** |
| **Analytics Calculations** | Exact `Decimal` calculations (`CTR`, `CPC`, `CPA`, `Conversion Rate`, `Budget Utilization`, `ROAS`), with `roas_available=false` when revenue/spend is zero | Verified live on simulated metric rows (`CTR=4.00%`, `ROAS=3.00x`), `test_analytics_api.py`, and `tests/analytics.spec.js` | **PASS** |
| **Budget Optimizer** | Rule-based `0–100` score & reallocation suggestions (`increase`, `decrease`, `maintain`, `insufficient_data`) within total budget cap; never mutates DB budgets | Verified live (`within_total_budget_cap: true`, DB `total_budget` unchanged at `4000.00`), `test_optimizer_and_alerts.py`, and `tests/optimizer.spec.js` | **PASS** |
| **Alerts & Notifications** | Idempotent 7-rule evaluation, severity/read filters, mark read/unread scoped per owner | Verified live (`POST /alerts/evaluate`, `PATCH /alerts/{id}/read`), `test_optimizer_and_alerts.py`, and `tests/alerts.spec.js` | **PASS** |
| **Reports & CSV Export** | Summary JSON + RFC-4180 CSV downloads (`campaigns.csv`, `platforms.csv`, `spending.csv`) exposing `Content-Disposition` via CORS | Verified live across all 3 CSV endpoints with `Access-Control-Expose-Headers: Content-Disposition`, `test_reports_and_settings.py`, and `tests/reports.spec.js` | **PASS** |
| **User Settings & Platforms** | Per-user preferences & threshold persistence (`budget_warning_pct < budget_critical_pct`), `PATCH /platforms/{id}` toggle | Verified live (`PUT`/`GET /settings`, `422` validation, `INR` vs `USD` user isolation, restart survival), `test_reports_and_settings.py`, and `tests/settings.spec.js` | **PASS** |
| **Navigation & Route Protection** | Public auth routes, protected workspace guards, catch-all fallback redirect (`/` vs `/login`), Vite HTTP `200` delivery | Verified in `router/index.js`, `tests/auth.spec.js`, and live Vite dev server HTTP probe across all 10 routes + `/favicon.svg` | **PASS** |
| **Error & Loading States** | Graceful HTTP `401`/`404`/`409`/`422`/`503` responses, network failure helper message, loading skeletons & retry buttons | Verified in `main.py`, `client.js`, all view specs (`Vitest`), and live negative E2E cases | **PASS** |
| **Live GUI Browser Visual/Console Check** | Live interactive Chrome/Edge DevTools inspection of console, network waterfall, canvas charts, and responsive viewports | Automated GUI browser tooling (`DevToolsActivePort`, Playwright, Selenium) unavailable in environment; owner previously inspected desktop/tablet/mobile layouts manually | **MANUAL CHECK REQUIRED** |

---

## 2. Complete 17-Step User Journey Results (Isolated Live Backend + Restart)

Executed end-to-end against a real FastAPI `uvicorn` server backed by an isolated Alembic-migrated SQLite database and settings file (preserving the real workspace DB baseline untouched at `platforms=3, users=2, campaigns=12, metrics=110, alerts=11, recs=9`):

1. **Health Check**: `GET /api/v1/health` -> `200` (`api_status=running`, `database_status=connected`).
2. **Auth Registration**: `POST /api/v1/auth/register` -> `201`; verified DB `hashed_password` starts with `$argon2id$` and is omitted from responses.
3. **Unauthenticated Protection**: Verified 8 private endpoints return `401` without a Bearer token.
4. **Empty Dashboard State**: Verified `GET /api/v1/analytics/overview` returns `total_campaigns == 0` (triggering `DemoCampaignPreview` on frontend without inserting DB rows).
5–8. **Campaign CRUD + Search/Filter**: Created 2 campaigns across Google Ads & Instagram, edited `total_budget`, filtered by `platform=instagram&status=paused&search=Social`, deleted the second campaign (`204` + `404` confirm).
9. **Analytics Calculations**: Seeded simulated metric row and confirmed `CTR=4.00%`, `ROAS=3.00x`, and daily time-series response.
10. **Budget Optimizer**: Confirmed `within_total_budget_cap=true` and campaign `total_budget` remained `4000.00` untouched.
11. **Alerts**: Evaluated alerts (`created_count >= 1`) and marked alert `is_read=true`.
12–13. **Reports & CSV Export**: Fetched `/reports/summary` and all 3 CSV endpoints with CORS `Content-Disposition` exposure.
14. **Settings Persistence**: Updated preferences (`USD`, `DD/MM/YYYY`, `last_30_days`) and thresholds (`80%`/`95%`).
15. **Multi-User Data Isolation**: Second user (`User B`) verified `0` campaigns, `404` on `User A` resources, and isolated `INR` default settings.
16–17. **Logout, Restart & Re-Login Persistence**: Logged out `User A` (`POST /auth/logout` -> `401`), terminated and restarted `uvicorn`, confirmed revoked token remained `401` after restart, logged back in, and verified campaign, read alert state, and `USD` settings persisted cleanly.

---

## 3. Security & Data Isolation Verification Summary

- Password hashes verified in SQLite (`$argon2id$`); zero plaintext storage.
- Server-side `jti` revocation survives server restart via `revoked_tokens`.
- Cross-user isolation enforced on campaigns, analytics, optimizer, alerts, reports, and per-user settings (`backend/data/app_settings.json`).
- Existing production-ready SQLite baseline confirmed completely untouched (`POST_QA_DB == BASELINE`).

---

## 4. Automated Test & Build Results

- **Backend Pytest (`.\.venv\Scripts\pytest.exe -v`)**: **59 passed, 1 warning** (matches Stage 7 baseline: `59` tests).
- **Frontend Vitest (`npm test`)**: **8 test files passed, 25 tests passed** (matches Stage 7 baseline: `25` tests).
- **Frontend Production Build (`npm run build`)**: **Passed** (`1802 modules transformed`, `dist/index.html`, `dist/assets/*.css`, `dist/assets/*.js`).

---

## 5. Manual Browser Verification Checklist (For Final Owner Sign-Off)

1. Start Backend (`backend/`): `.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000`
2. Start Frontend (`frontend/`): `npm run dev`
3. Open `http://localhost:5173/register` in Edge/Chrome, open **F12 DevTools -> Console & Network**, and walk through Registration -> Dashboard (`DEMO DATA` if empty) -> Campaigns CRUD -> Analytics -> Optimizer -> Alerts -> Reports + CSV download -> Settings -> Sign out -> Sign in across desktop (`>= 1280px`) and mobile (`~390px`) widths.
4. Confirm zero red Console errors, zero failed HTTP requests, Chart.js canvas graphs render crisply, and CSV downloads succeed.

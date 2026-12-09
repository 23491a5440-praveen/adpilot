# AdPilot Project Report

**Project Title:** AdPilot – AI-Powered Advertising Campaign Management & Budget Optimizer  
**Current Milestone:** Stage 7 – Final Documentation, Security Audit & Deployment Preparation  

---

## 1. Problem Statement & Objectives

Modern digital advertisers run campaigns simultaneously across channels such as Google Ads, Instagram, and YouTube. Tracking budgets, click efficiency, acquisition cost, pacing alerts, and reallocation decisions manually in spreadsheets leads to delayed reaction to overspend, inconsistent metrics, and opaque budget decisions.

**AdPilot** addresses this with a full-stack SaaS web platform that:
1. Centralizes multi-channel campaign CRUD management with strict validation.
2. Computes accurate performance metrics (`CTR`, `CPC`, `CPA`, `Conversion Rate`, `Budget Utilization %`, and honest `ROAS`).
3. Provides transparent, deterministic `0–100` optimization scores and capped budget reallocation recommendations without mutating budgets automatically.
4. Monitors campaigns with 7 idempotent rule-based alert detectors.
5. Delivers isolated multi-user workspaces secured by Argon2id and revocable JWT authentication.

---

## 2. Implemented Capabilities (Stages 1–7)

| Stage / Area | Key Deliverables Implemented |
|---|---|
| **Core Backend & Schema** | FastAPI app factory, SQLAlchemy 2.0 ORM (7 tables), Alembic migrations, Windows SQL Server `pyodbc` + SQLite URL config, idempotent demo seeder |
| **Campaign Management** | REST CRUD (`/api/v1/campaigns`), pagination, platform/status/search filters, budget/date cross-field validation, Vue modal workflows |
| **Analytics Engine** | Pure `Decimal` metric calculator, `/analytics/overview`, `/campaign-performance`, `/campaign-comparison`, `/budget-summary`, Chart.js views |
| **Budget Optimizer & Alerts** | Read-only advisory optimizer enforcing `within_total_budget_cap`, 7 idempotent alert rules, `/alerts` triage & read toggle |
| **Reports & Settings** | Campaign/Platform/Spending reports, RFC-4180 CSV downloads with CORS `Content-Disposition`, per-user preferences & threshold validation |
| **Auth, Isolation & Brand UI** | Argon2id + HS256 JWT + `revoked_tokens`, strict `user_id` scoping, solid SaaS palette (`#FFFFFF`, `#172554`, `#2563EB`, `#F3F4F6`, `#111827`), geometric **A** SVG logo & favicon, minimal auth screens, `DEMO DATA` dashboard preview separation |
| **QA & Handover Docs** | Live isolated FastAPI + SQLite + restart persistence QA, catch-all router fix, complete `README.md` + 8-document `docs/` suite |

---

## 3. Key Engineering & Product Design Decisions

- **Advisory Optimizer Safety**: Budget optimization never edits `campaigns.total_budget` automatically and always caps total suggested allocation at existing total budget.
- **Honest ROAS Reporting**: When revenue or spend is zero or unavailable, `roas_available` returns `false` and the UI displays `"Unavailable"` instead of inventing a return ratio.
- **Demo vs. Real Data Separation**: Empty workspaces display `Summer Product Promotion – Demo` (`DEMO DATA`, static frontend preview) below an explicit `No real campaigns yet` state; once real campaigns exist, only live database analytics are rendered.
- **Clean Solid-Palette Identity**: Consistent minimalist `#FFFFFF`, `#172554`, `#2563EB`, `#F3F4F6`, and `#111827` design system with simplified Login/Register views and reusable `AdPilotLogo.vue`.

---

## 4. Quality Assurance Summary

- **Backend Automated Tests**: `59 passed` (`pytest`) covering health checks, SQL URL building, Alembic models/constraints, Argon2id/JWT/isolation, CRUD, analytics math, optimizer budget caps, alerts, reports CSV + CORS headers, and settings.
- **Frontend Automated Tests**: `25 passed` across 8 test suites (`vitest`) covering auth guards, simplified auth views, dashboard real-vs-demo separation, campaigns, analytics, optimizer, alerts, reports, and settings.
- **Live Restart Persistence**: Confirmed SQLite campaign/alert state and JSON user settings survive backend server termination and restart.
- **Production Build**: Vite production build compiles cleanly (`frontend/dist/`).

---

## 5. Limitations & Future Scope

### Current Limitations
- Simulated ad metrics (`is_simulated = true`) and static sample campaign preview rather than live external ad-network OAuth/API ingestion.
- Automated tests and live integration executed against SQLite; live Microsoft SQL Server Express execution was not verified in this environment.
- Per-user settings persist in local JSON (`backend/data/app_settings.json`), and `advertising_platforms.is_active` is shared globally.
- Interactive GUI browser rendering and responsive breakpoints require manual browser verification alongside unit tests.

### Recommended Future Enhancements
- Integrate live Google Ads, Meta Marketing, and YouTube Analytics API connectors.
- Move user settings into a database table and add per-user platform enablement.
- Execute CI tests against live Microsoft SQL Server Express / production SQL Server and add Playwright GUI browser tests.

# AdPilot – Technical Project Explanation (Interview Guide)

This document summarizes the engineering architecture, design trade-offs, security model, and core technical talking points for **AdPilot – AI-Powered Advertising Campaign Management & Budget Optimizer**.

---

## 1. Elevator Pitch (30 Seconds)

"AdPilot is a full-stack multi-user SaaS web application built with **Vue 3, FastAPI, SQLAlchemy 2.0, and Alembic**. It lets marketing teams manage campaigns across Google Ads, Instagram, and YouTube, analyze efficiency metrics like CTR, CPC, CPA, and ROAS, detect budget risks across 7 idempotent alert rules, review explainable rule-based budget reallocation recommendations without auto-mutating spend, and export RFC-4180 CSV reports—all isolated per user behind Argon2id and revocable JWT authentication."

---

## 2. Core Architecture & Layering

- **Frontend (`Vue 3 + Vite + Vue Router + Chart.js`)**:
  - `api/client.js` wraps `fetch` with automatic `Authorization: Bearer <token>` injection, DRF/FastAPI validation error extraction, and centralized `401` session-expiration redirects.
  - `router/index.js` protects authenticated workspace routes, exposes guest-only `/login` and `/register`, and includes an auth-aware catch-all fallback route.
  - `stores/auth.js` manages reactive session state backed by `localStorage`.
- **Backend (`FastAPI + Python 3.13`)**:
  - Clean separation of concerns: **Routers** (HTTP contracts & auth dependency injection) -> **Services** (business rules, `Decimal` math calculators, alert engine, optimizer scoring) -> **Repositories** (parameterized SQLAlchemy 2.0 queries scoped strictly by `user_id`).
- **Database (`SQLAlchemy 2.0 + Alembic`)**:
  - 7 normalized tables (`users`, `revoked_tokens`, `advertising_platforms`, `campaigns`, `campaign_performance_metrics`, `budget_recommendations`, `campaign_alerts`) with database-level `CHECK` constraints, unique composite indexes, and `ON DELETE CASCADE` integrity.
  - Runs seamlessly on **SQLite** for zero-setup local development while preserving **Microsoft SQL Server (`pyodbc` + ODBC Driver 18)** compatibility via environment-driven URL resolution (`config.py`) and Alembic batch migrations.

---

## 3. Important Engineering Decisions & Trade-Offs (Great Interview Talking Points)

1. **Precision Financial Math with `Decimal` & Honest `ROAS`**:
   - All spend, budget, CPC, CPA, and ROAS calculations use Python `Decimal` rather than binary floats to avoid rounding drift. When revenue or spend is `0`, AdPilot explicitly returns `roas_available = false` (`"Unavailable"` in UI) instead of dividing by zero or faking ROAS.
2. **Deterministic, Safe Budget Optimizer**:
   - Instead of opaque "black-box" AI or risky auto-bidding, AdPilot uses an explainable 4-factor `0–100` scoring heuristic (`CTR 0–25`, `Conv Rate & CPA 0–35`, `ROAS/CPC 0–25`, `Pacing 0–15`), caps total suggested budget at the existing total portfolio budget (`within_total_budget_cap`), and never writes budget mutations automatically.
3. **Stateless JWT + Stateful Logout Revocation**:
   - Standard JWTs cannot be invalidated on logout alone. AdPilot generates a unique `jti` UUID per token and inserts logged-out `jti` values into `revoked_tokens`, checked by `get_current_token_payload` on every protected API call.
4. **Strict Demo vs. Real Data Isolation**:
   - New users with zero campaigns see a read-only `DEMO DATA` campaign preview (`Summer Product Promotion – Demo`) sourced purely from static frontend data (`demoData.js`), visually separated beneath `"No real campaigns yet"`. Once real campaigns exist in the DB, the demo block disappears completely.
5. **Cross-Origin CSV Downloads (`Content-Disposition` CORS Fix)**:
   - Because browser `fetch()` strips custom headers across origins unless allowed, FastAPI configures `expose_headers=["Content-Disposition"]` on `CORSMiddleware` so authenticated JS Blob downloads preserve server-generated filenames.

---

## 4. Common Interview Q&A Prompts

- **Q: Why use a repository + service layer instead of querying SQLAlchemy inside FastAPI routes?**
  *A:* Isolating queries in `repositories/` guarantees every query consistently filters by `user_id`, keeps `Decimal` analytics/optimizer calculations testable in pure Python (`analytics_calculator.py`), and decouples HTTP error mapping from domain logic.
- **Q: How do you prevent multi-user data leaks?**
  *A:* Every private route resolves `current_user` via `Depends(get_current_user)`, passes `user_id=current_user.id` down to repositories, returns `404` (not `403`) for unowned IDs to avoid resource enumeration, and scopes JSON settings by `user_<id>`.
- **Q: How did you handle SQLite vs. Microsoft SQL Server differences?**
  *A:* Used SQLAlchemy 2.0 types, enabled `PRAGMA foreign_keys=ON` on SQLite connections in `database.py`, used Alembic `render_as_batch` / `batch_alter_table` for table alterations (`95fded20c7c8`), and normalized relative `sqlite:///./...` paths in `config.py`.
- **Q: What would you improve before scaling this to production?**
  *A:* Run live integration tests against SQL Server Express / production SQL Server, move `app_settings.json` into a `user_settings` DB table, schedule cleanup of expired `revoked_tokens`, add per-user platform enablement overrides, and add Playwright GUI E2E tests in CI.

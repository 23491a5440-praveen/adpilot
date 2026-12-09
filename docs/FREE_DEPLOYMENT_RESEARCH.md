# AdPilot – Free Hosting Research & Database Compatibility Audit (Stage 9B)

**Audit Date:** 2026-12-07  
**Scope:** Strictly research & planning (`₹0` budget, no paid tiers, no credit cards required, no live deployment performed).

---

## 1. Existing Architecture & Deployment Audit

Inspected directly from the current AdPilot codebase:

- **Frontend (`frontend/`)**: Vue 3 (`^3.5.13`), Vue Router (`^4.6.5`), Chart.js (`^4.6.2` + `vue-chartjs`), `lucide-vue-next`, Vite (`^6.0.3`). Build command: `npm run build` -> outputs static files to `frontend/dist/`. API URL comes from compile-time `VITE_API_BASE_URL` (defaults to `http://localhost:8000/api/v1` in [client.js](../frontend/src/api/client.js)). History-mode routing requires SPA fallback to `index.html`.
- **Backend (`backend/`)**: Python 3.13, FastAPI (`>=0.115.0`), Uvicorn (`>=0.32.0`), SQLAlchemy 2.0, Alembic, `pwdlib[argon2]`, `PyJWT`. Startup command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. CORS origins come from comma-separated `BACKEND_CORS_ORIGINS` (with `expose_headers=["Content-Disposition"]` for CSV downloads).
- **Database (`backend/app/core/config.py`, `database.py`, `alembic/`)**: Local dev runs on SQLite (`DATABASE_URL=sqlite:///./data/adpilot_dev.db`); MSSQL Express config (`pyodbc`, `MSSQL_*`) exists cleanly.
- **File Storage Gap Identified**: User preferences & alert thresholds currently persist to `backend/data/app_settings.json` ([settings_service.py](../backend/app/services/settings_service.py)), and rate-limiting buckets live in process memory ([auth_service.py](../backend/app/services/auth_service.py)). Free backend PaaS hosts use **ephemeral local disks** that reset on sleep/restart/redeploy.
- **Password Recovery**: `POST /api/v1/auth/forgot-password` & `/reset-password` use standard `smtplib`, require `APP_ENV=production` (`DEV_RETURN_RESET_LINK` forcibly ignored), valid HTTPS `FRONTEND_BASE_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`.

---

## 2. Free Frontend Hosting Comparison

| Provider | Free Plan | Bandwidth & Requests | Build Limits | Credit Card Required? | Key Restrictions / Portfolio Suitability |
|---|---|---|---|---|---|
| **Cloudflare Pages** *(Recommended)* | Free | **Unlimited** static bandwidth & requests | 500 builds/mo, 1 concurrent build, 20 min timeout, 25 MiB max file | **No** (for standard Pages static hosting) | Functions/SSR share 100k/day Workers quota, which AdPilot doesn't need (pure SPA). Excellent SPA fallback and global CDN. |
| **Vercel** | Hobby | **100 GB** Fast Data Transfer/mo, 1M CDN requests | 100 deploys/day | **No** | Strictly **personal, non-commercial use only**; pauses if limits exceeded. |
| **Netlify** | Free (Post-Sept 2025 Credit Model) | **300 credits/mo total pool** (`20 credits/GB` -> ~15 GB max if 0 deploys) | `15 credits` per production deploy (flat) | **No** | Hard stop (sites pause when 300 credits run out). Much tighter effective bandwidth than Cloudflare Pages or Vercel. |

---

## 3. Free FastAPI Backend Hosting Comparison

| Provider | Free Allowance | Compute / RAM | Idle Sleep & Cold Start | Credit Card Required? | Portfolio Suitability |
|---|---|---|---|---|---|
| **Render** *(Recommended)* | **750 instance hrs/mo**, **5 GB/mo** outbound bandwidth (Hobby workspace) | 512 MB RAM, fractional shared CPU (~0.1 CPU) | Spins down after **15 min** idle; **~30–60s cold start** | **No** | Best zero-card free host for FastAPI; ephemeral disk wipes on restart/deploy. Exceeding hours/bandwidth suspends rather than surprise-billing when no card is on file. |
| **Railway** | 30-day $5 trial, then **$1/mo** recurring free resource usage | Metered CPU/RAM | Sleeps after **5–10 min** outbound inactivity | **No** | $1/mo metered usage exhausts quickly under continuous requests, pausing until next cycle. |
| **Fly.io** | $5/mo allowance (after $1 7-day no-card trial) | Shared-CPU VMs | Scales as configured | **Yes** (for recurring $5/mo) | **Risky for ₹0 budget:** exceeding $5 auto-bills the entire month from the first cent. |
| **Koyeb** | 1 web service (512 MB, 0.1 vCPU) | 512 MB RAM | Sleeps after 1 hr | **Yes** | Requires card verification with a temporary **$29 pre-authorization hold**. |
| **Hugging Face Spaces** | CPU Basic (static HTML / limited ZeroGPU Gradio) | 2 vCPU, 16 GB RAM | Sleeps on inactivity | No (account) / **Yes for Docker SDK** | **Custom Docker SDK now requires paid PRO ($9/mo)** for standard new accounts. |

---

## 4. Free Managed Database Comparison

| Provider | Storage Limit | Compute / Expiry Policy | Egress / Limits | Credit Card Required? | Suitability for AdPilot |
|---|---|---|---|---|---|
| **Neon PostgreSQL** *(Recommended)* | **1 GB** per project | **100 CU-hrs/mo**, scales to zero after **5 min** idle, **never expires** | 5 GB egress/mo, 10 branches | **No** | Best fit: permanent free PostgreSQL, generous 1 GB cap, no 30-day deletion, scales cleanly alongside Render Free sleep behavior. |
| **Supabase PostgreSQL** | **500 MB** per project | Pauses after **7 days** of low DB query activity (manual dashboard resume; 1-year retention) | 5 GB egress/mo, max 2 active projects | **No** | Viable alternative, though 7-day auto-pause requires manual unpausing if portfolio sits idle for a week. |
| **Render Free PostgreSQL** | ~1 GB | **Expires strictly 30 days after creation** (+14-day grace before deletion) | — | **No** | **Not suitable** for persistent portfolio hosting due to 30-day expiration. |

---

## 5. Free SMTP Email Comparison (Password Recovery)

| Provider | Daily Free Quota | Credit Card Required? | Notes |
|---|---|---|---|
| **Brevo Free SMTP** *(Recommended)* | **300 emails/day** | **No** | Dedicated transactional SMTP (`smtp-relay.brevo.com:587`), adds "Sent with Brevo" footer on free tier; avoids exposing personal Gmail credentials. |
| **Gmail SMTP (App Password)** | ~500 emails/day (personal) | No | Requires Google 2FA + App Password; personal-use only, stricter deliverability/rate checks for automated apps. |

---

## 6. Database Compatibility Analysis (SQLite vs. PostgreSQL vs. Microsoft SQL Server)

| Criterion | Option A: Keep SQLite | Option B: Migrate to PostgreSQL *(Recommended)* | Option C: Microsoft SQL Server |
|---|---|---|---|
| **SQLAlchemy 2.0 Model Compatibility** | Native (verified live) | **Native:** All 7 models (`Integer`, `String`, `Boolean`, `Numeric(12,2)`, `Date`, `DateTime`, `CURRENT_TIMESTAMP`, `CheckConstraint`, `ForeignKey`) map cleanly to PostgreSQL | Configured (`mssql+pyodbc://`), tested offline & via unit tests; not live-tested here |
| **Alembic Migration Changes** | None (`c4b8d19e2f01` already applied locally) | Existing 3 revisions use standard `op.create_table` & `batch_alter_table` which execute on PostgreSQL; requires installing a PostgreSQL driver (e.g., `psycopg[binary]`) and normalizing `postgres://` -> `postgresql://` if supplied by host | Existing migrations support MSSQL T-SQL (`alembic upgrade head --sql`), requires ODBC Driver 18 |
| **Free Cloud Hosting Support** | **Poor on free PaaS:** Ephemeral container disks (e.g., Render Free) wipe `adpilot_dev.db` on every restart/deploy | **Excellent:** Neon & Supabase provide managed, persistent, free PostgreSQL with TLS without credit cards | **Poor at ₹0:** No zero-card forever-free managed MSSQL host; PaaS containers require Microsoft ODBC Driver 18 system libraries |
| **Persistence & Backups** | Manual file copy locally; **data loss risk** on cloud restarts | Persistent cloud volumes, automatic WAL durability, Neon branching/snapshots | Persistent when self-hosted on Windows Express; complex to host free publicly |
| **Recommended Choice** | Local Windows development only | **PRODUCTION CHOICE** | Optional enterprise/local Windows target |

> **Important Pre-Migration Note for Future Deployment Stage:**  
> Moving `backend/data/app_settings.json` into a PostgreSQL `user_settings` table (plus adding `psycopg[binary]` to `requirements.txt` and a small platform-only catalog seeder for `google_ads`, `instagram`, `youtube`) should be completed right before deploying to Render + Neon so user currency/threshold preferences survive Render container restarts.

---

## 7. Password Recovery Deployment Readiness Check

- **Production Guard (`APP_ENV=production`)**: Verified in [config.py](../backend/app/core/config.py) — forces `allow_dev_reset_link` to `False` even if `DEV_RETURN_RESET_LINK=true`, and raises `RuntimeError` if `AUTH_SECRET_KEY` is blank.
- **SMTP Requirement**: When `SMTP_HOST` and `SMTP_FROM_EMAIL` are unset in production, `/api/v1/auth/forgot-password` returns HTTP `503` without pretending email delivery or exposing tokens.
- **HTTPS & Reset Links**: Production `FRONTEND_BASE_URL` must use `https://` so emailed `/reset-password?token=...` links are encrypted in transit.
- **Session & Token Security**: Tokens use `secrets.token_urlsafe(32)`, store only SHA-256 digests (`password_reset_tokens`), expire in `15` minutes, enforce single use (`used_at`), rate-limit requests (`429`), and increment `users.token_version` so existing JWTs fail immediately (`401`).

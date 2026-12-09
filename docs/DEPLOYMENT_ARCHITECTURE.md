# AdPilot – Recommended Zero-Cost Deployment Architecture (Stage 9B)

**Total Estimated Ongoing Cost:** **₹0 / $0 per month** (no credit card required on any recommended provider).

---

## 1. Selected Free Stack

| Layer | Recommended Provider | Free Tier Spec | Role |
|---|---|---|---|
| **Frontend Hosting** | **Cloudflare Pages** | Unlimited static bandwidth/requests, 500 builds/mo, HTTPS CDN, no card | Builds `frontend/dist` (`npm run build`) and serves Vue 3 SPA globally with SPA fallback. |
| **Backend API Hosting** | **Render (Free Web Service)** | 512 MB RAM, 750 hrs/mo, 5 GB egress/mo, HTTPS, no card | Runs FastAPI (`uvicorn app.main:app`) REST API (`/api/v1/*`) and `/docs`. |
| **Managed Database** | **Neon PostgreSQL (Free)** | 1 GB storage, 100 CU-hrs/mo, never expires, TLS, no card | Stores `users`, `campaigns`, `campaign_performance_metrics`, `budget_recommendations`, `campaign_alerts`, `revoked_tokens`, `password_reset_tokens`, and `advertising_platforms`. |
| **SMTP Email Service** | **Brevo Free SMTP** | 300 transactional emails/day, no card | Sends `/reset-password?token=...` password recovery emails from FastAPI via `smtplib` (`STARTTLS` port `587`). |

---

## 2. System Communication Architecture

```mermaid
flowchart LR
    User["User Browser (HTTPS)"] -->|"Static HTML, CSS, JS + SPA Routes"| CF["Cloudflare Pages\n(Vue 3 + Vite dist/)"]
    User -->|"REST JSON + CSV Requests\nAuthorization: Bearer JWT\nCORS Origin Checked"| Render["Render Free Web Service\n(FastAPI + Uvicorn)"]
    Render -->|"SQLAlchemy + psycopg\nTLS (sslmode=require)"| Neon["Neon PostgreSQL\n(Managed 1 GB Free DB)"]
    Render -->|"SMTP STARTTLS (Port 587)\nPassword Reset Emails"| Brevo["Brevo Free SMTP\n(300 emails/day)"]
    Brevo -.->|"HTTPS Reset Link\n/reset-password?token=..."| User
```

---

## 3. Request & Data Flows

1. **Initial Page Load**: Browser fetches `index.html`, `favicon.svg`, and hashed JS/CSS bundles from Cloudflare Pages over HTTPS. Vue Router handles `/login`, `/register`, `/forgot-password`, `/reset-password`, and workspace routes client-side (`index.html` fallback).
2. **Authentication & API Calls**: Frontend reads `VITE_API_BASE_URL` (pointing to `https://<render-service>.onrender.com/api/v1`) and sends JSON/CSV `fetch()` requests directly to Render. Render's `CORSMiddleware` allows `https://<pages-project>.pages.dev` (plus custom domain if configured) and exposes `Content-Disposition` for CSV downloads.
3. **Database Queries**: FastAPI connects to Neon over TLS using `DATABASE_URL` (`postgresql+psycopg://...?sslmode=require`). When idle > 5 min, Neon suspends compute cleanly and wakes automatically on the next Render query.
4. **Password Recovery**: When a user submits `/forgot-password`, Render generates a random token, stores its SHA-256 hash in Neon (`15`-minute expiry), and sends the HTTPS `FRONTEND_BASE_URL/reset-password?token=...` email via Brevo SMTP. Confirming `/reset-password` increments `users.token_version` in Neon, invalidating active JWTs across all sessions.

---

## 4. Operational Trade-Offs to Expect on Free Tier

- **Render 15-Minute Sleep Cold Start**: First HTTP request after 15 minutes of inactivity takes ~30–60 seconds while Render wakes FastAPI (plus ~1–2s for Neon scale-to-zero wakeup).
- **Ephemeral Backend Disk**: Render Free discards local container files on restart/deploy. `backend/data/app_settings.json` preferences reset unless migrated into a PostgreSQL `user_settings` table prior to launch.
- **Keep Local Windows Dev Clean**: Local development on Windows continues using SQLite (`backend/data/adpilot_dev.db`) and PowerShell 5.1 with zero Docker/WSL required.

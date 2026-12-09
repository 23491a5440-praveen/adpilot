# AdPilot – 16-Step Future Deployment Roadmap (Stage 9B)

This roadmap defines the exact sequence for a future zero-cost deployment using **Cloudflare Pages + Render Free + Neon PostgreSQL + Brevo SMTP**. Each step includes prerequisites, risks, and rollback considerations. **Do not execute until approved.**

---

## Phase 1: Account Setup & Pre-Deploy Database Prep

### Step 1: Confirm Provider Stack
- **Prerequisites:** Completed Stage 9A & 9B review; repository clean.
- **Action:** Lock stack (Cloudflare Pages, Render Free Web Service, Neon Free PostgreSQL, Brevo Free SMTP).
- **Risks:** Free-tier policies can change; re-verify limits right before signup.
- **Rollback:** Stack is modular (`DATABASE_URL` and `VITE_API_BASE_URL`); swap any layer independently.

### Step 2: Create Provider Accounts Manually
- **Prerequisites:** Verified personal email address (no credit card required for any chosen tier).
- **Action:** Manually create accounts on Neon, Render, Cloudflare, and Brevo; enable 2FA on each account.
- **Risks:** Selecting paid trial defaults during onboarding.
- **Rollback:** Decline trial upgrades and stay strictly on Free/Hobby plans with no card attached.

### Step 3: Create Production PostgreSQL Database (Neon)
- **Prerequisites:** Neon account; pre-deploy prep adding PostgreSQL driver (`psycopg[binary]`) to `backend/requirements.txt`.
- **Action:** Create Neon project (1 GB Free tier), copy pooled/direct `DATABASE_URL` with `sslmode=require`, and keep region close to your Render region (e.g., US-East or Singapore).
- **Risks:** Region mismatch increases query latency; missing `sslmode=require` fails TLS connections.
- **Rollback:** Delete/recreate Neon branch or database cleanly with zero cost.

---

## Phase 2: Backend Deployment & Migrations

### Step 4: Configure Backend Environment Variables (Render)
- **Prerequisites:** Render Free Web Service created (Root directory: `backend`); Neon `DATABASE_URL`; generated 48-byte `AUTH_SECRET_KEY`.
- **Action:** Set `APP_ENV=production`, `AUTH_SECRET_KEY`, `DATABASE_URL`, `BACKEND_CORS_ORIGINS` (placeholder or planned Cloudflare URL), `FRONTEND_BASE_URL`, `DEV_RETURN_RESET_LINK=false`, and Brevo `SMTP_*` keys in Render Environment tab.
- **Risks:** Leaving `APP_ENV=development` or missing `AUTH_SECRET_KEY` breaks startup (`RuntimeError`) or exposes dev settings.
- **Rollback:** Update environment variables in Render dashboard and trigger redeploy.

### Step 5: Run Database Migrations & Seed Default Platforms
- **Prerequisites:** `DATABASE_URL` connected; `psycopg` installed in backend build.
- **Action:** Run `alembic upgrade head` against Neon (`204c82568a19` -> `95fded20c7c8` -> `c4b8d19e2f01`), then seed only the 3 `advertising_platforms` (`google_ads`, `instagram`, `youtube`) without creating dummy users.
- **Risks:** Missing `advertising_platforms` rows cause `404` when users create their first campaign.
- **Rollback:** Run `alembic downgrade` or restore from Neon point-in-time branch snapshot.

### Step 6: Deploy FastAPI Backend (Render)
- **Prerequisites:** Migrations applied cleanly; Render Build Command `pip install -r requirements.txt` and Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **Action:** Trigger initial Render deployment and monitor build/startup logs (verify zero secrets printed).
- **Risks:** Memory exceeding 512 MB RAM or Python version mismatch (`3.13` / `3.11`).
- **Rollback:** Pin Python version via `.python-version` / `PYTHON_VERSION` env var and rollback to prior Render deploy.

### Step 7: Verify Backend Health
- **Prerequisites:** Render deploy live (`https://<backend>.onrender.com`).
- **Action:** Request `GET /api/v1/health` and confirm `api_status: "running"`, `database_status: "connected"`, and HTTP `200` on `/docs`.
- **Risks:** 503 database unavailable if Neon URL lacks SSL or driver fails.
- **Rollback:** Inspect Render runtime logs, fix `DATABASE_URL` or migrations, redeploy.

---

## Phase 3: Frontend Deployment & Cross-Origin Wiring

### Step 8: Configure Frontend API Base URL
- **Prerequisites:** Confirmed Render HTTPS URL (`https://<backend>.onrender.com`).
- **Action:** Set `VITE_API_BASE_URL=https://<backend>.onrender.com/api/v1` in Cloudflare Pages environment variables.
- **Risks:** HTTP instead of HTTPS causes browser Mixed Content errors; missing `/api/v1` suffix breaks all API calls.
- **Rollback:** Update `VITE_API_BASE_URL` and trigger a fresh Cloudflare Pages build.

### Step 9: Deploy Vue Frontend (Cloudflare Pages)
- **Prerequisites:** Cloudflare Pages project connected (Root directory: `frontend`, Build command: `npm run build`, Output directory: `dist`).
- **Action:** Deploy and verify `https://<app>.pages.dev` loads assets and `/favicon.svg`.
- **Risks:** Direct refresh on `/campaigns` or `/reset-password` returning 404 if custom 404 page overrides Cloudflare's default SPA fallback.
- **Rollback:** Revert deployment instantly in Cloudflare Pages deployment history (0-cost instant rollback).

### Step 10: Finalize CORS & Domain URLs
- **Prerequisites:** Live Cloudflare Pages HTTPS URL known.
- **Action:** Update Render `BACKEND_CORS_ORIGINS` and `FRONTEND_BASE_URL` to match exact `https://<app>.pages.dev` (plus custom domain if added) and redeploy Render.
- **Risks:** Trailing `/` in `BACKEND_CORS_ORIGINS` breaks browser CORS origin matching; missing `Content-Disposition` breaks CSV filenames.
- **Rollback:** Correct origin string in Render environment variables and redeploy.

---

## Phase 4: End-to-End Production Acceptance Testing

### Step 11: Configure & Verify SMTP (Brevo)
- **Prerequisites:** Verified sender address in Brevo; `SMTP_HOST=smtp-relay.brevo.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`.
- **Action:** Confirm credentials in Render environment variables without logging keys.
- **Risks:** Unverified sender domain causing Brevo rejection or spam-folder placement.
- **Rollback:** Disable reset via temporary maintenance notice or switch verified sender email in Brevo.

### Step 12: Test Registration & Login
- **Action:** Register a test account at `/register`, verify `/login`, inspect DevTools Network & Console (first request after idle may take ~30–60s for Render wakeup), log out, and verify protected routes redirect to `/login`.
- **Risks:** JWT secret mismatch or clock skew.
- **Rollback:** Rotate `AUTH_SECRET_KEY` cleanly if compromised (re-authenticating users).

### Step 13: Test Campaign CRUD & Analytics
- **Action:** Verify empty workspace shows `"No real campaigns yet"` + `DEMO DATA` preview; create a real campaign, edit it, verify search/filters, confirm Demo preview disappears, check Analytics/Optimizer/Alerts/Reports, and export CSV (confirming filename header).
- **Risks:** Missing platform catalog rows or CORS blocking `Content-Disposition`.
- **Rollback:** Delete test campaign cleanly via UI and fix platform seed/CORS if needed.

### Step 14: Test Password Recovery Live
- **Action:** Submit `/forgot-password` for known & unknown emails (verify generic `200` message and zero `dev_reset_url`), open emailed `https://.../reset-password?token=...` link, confirm reset, verify old password & old JWT session fail (`401`), and log in with new password.
- **Risks:** Email blocked or `FRONTEND_BASE_URL` still pointing to `localhost`.
- **Rollback:** Fix `FRONTEND_BASE_URL` / `SMTP_*` env vars on Render and re-test.

### Step 15: Test Security & Persistence
- **Action:** Register a second test user and confirm zero cross-user data leakage (`404` on other user IDs); wait or trigger a Render restart and confirm Neon PostgreSQL campaigns remain intact.
- **Risks:** Ephemeral `app_settings.json` losing preferences on Render restart if still file-backed.
- **Rollback:** Migrate preferences into PostgreSQL `user_settings` table before announcing general availability.

### Step 16: Final Public Website Verification & Cleanup
- **Action:** Delete temporary QA test accounts/campaigns from Neon if desired, confirm `/` & `/login` & `/favicon.svg` load cleanly on desktop & mobile browsers, and bookmark Render/Neon/Cloudflare/Brevo usage dashboards.

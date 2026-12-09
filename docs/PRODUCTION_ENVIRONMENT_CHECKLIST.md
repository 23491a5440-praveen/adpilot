# AdPilot – Production Environment & Pre-Launch Checklist (Stage 9B)

Use this checklist before executing actual deployment. **Do not commit real `.env` values, passwords, or JWT secrets.**

---

## 1. Backend Environment Variables (Render Web Service)

| Variable | Recommended Production Value / Format | Critical Check |
|---|---|---|
| `APP_NAME` | `AdPilot API` | Publicly visible in `/api/v1/health` and OpenAPI |
| `APP_ENV` | **`production`** | **Mandatory:** enforces `AUTH_SECRET_KEY` presence and forcibly disables `DEV_RETURN_RESET_LINK` |
| `API_V1_PREFIX` | `/api/v1` | Must match suffix in frontend `VITE_API_BASE_URL` |
| `BACKEND_CORS_ORIGINS` | `https://<your-pages-app>.pages.dev` *(no trailing slash)* | Exact HTTPS origin(s) of Cloudflare Pages frontend; never `*` |
| `AUTH_SECRET_KEY` | Random `>= 48`-char secret (`secrets.token_urlsafe(48)`) | Generate fresh for production; never reuse dev or `.env.example` keys |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Standard 1-hour JWT lifetime |
| `DATABASE_URL` | `postgresql+psycopg://<user>:<pass>@<neon-host>/<db>?sslmode=require` | Obtain from Neon Dashboard; enforce TLS (`sslmode=require`) |
| `FRONTEND_BASE_URL` | `https://<your-pages-app>.pages.dev` | Used to build HTTPS `/reset-password?token=...` links in emails |
| `PASSWORD_RESET_EXPIRE_MINUTES` | `15` | Short 15-minute single-use window |
| `PASSWORD_RESET_RATE_LIMIT_MAX` | `5` | Max reset requests per sliding window |
| `PASSWORD_RESET_RATE_LIMIT_WINDOW_SECONDS` | `900` | 15-minute rate-limit window |
| `SMTP_HOST` | `smtp-relay.brevo.com` *(for Brevo)* | Required for email recovery |
| `SMTP_PORT` | `587` | Standard STARTTLS port |
| `SMTP_USERNAME` | `<brevo-smtp-login>` | From Brevo SMTP settings (never commit) |
| `SMTP_PASSWORD` | `<brevo-smtp-key>` | From Brevo SMTP settings (never commit) |
| `SMTP_FROM_EMAIL` | Verified sender email address | Must match verified sender domain/address in Brevo |
| `SMTP_USE_TLS` / `SMTP_USE_SSL` | `true` / `false` | `TLS=true` for port `587`; `SSL=true` only for port `465` |
| `DEV_RETURN_RESET_LINK` | **`false`** | Never enable in production (also blocked by `APP_ENV=production`) |

---

## 2. Frontend Build Variables (Cloudflare Pages)

| Variable | Recommended Value | Notes |
|---|---|---|
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com/api/v1` | Injected at build time (`npm run build`) |
| Build Command | `npm run build` *(Root directory: `frontend`)* | Produces Vite bundle |
| Output Directory | `dist` *(i.e. `frontend/dist`)* | Static assets + `favicon.svg` |
| Node Version | `20` or `22` | Matches Vite 6 requirements |

---

## 3. Code Prep Items Needed Before Actual Deployment (Next Pre-Deploy Stage)

*(Identified during Stage 9B audit — not applied yet since Stage 9B is audit-only.)*
1. **Add PostgreSQL Driver**: Add `psycopg[binary]>=3.2.0,<4.0.0` (or `psycopg2-binary`) to `backend/requirements.txt` and normalize `postgres://` -> `postgresql+psycopg://` in `Settings.build_mssql_url()` if a host supplies `postgres://`.
2. **Persist Settings in Database (Recommended)**: Migrate `backend/data/app_settings.json` into a `user_settings` table so currency/threshold preferences survive Render Free container restarts.
3. **Platform Catalog Seeder**: Add an idempotent platform-only seed CLI or startup helper (`google_ads`, `instagram`, `youtube`) so a fresh production Neon database starts with active platforms without inserting sample user campaigns.

---

## 4. Security Verification Before Going Public

- [ ] Verify `APP_ENV=production` on backend.
- [ ] Verify `DEV_RETURN_RESET_LINK=false` and confirm `dev_reset_url` is `null`/absent in responses.
- [ ] Verify `AUTH_SECRET_KEY` is unique and not present anywhere in Git history.
- [ ] Verify `GET /api/v1/health` reports `database_status: "connected"`.
- [ ] Verify `BACKEND_CORS_ORIGINS` contains only exact HTTPS frontend origin(s).
- [ ] Verify `Content-Disposition` exposes properly on CSV export downloads from the deployed frontend.
- [ ] Verify `.env` and `backend/data/` / `backend/backups/` are never pushed to Git.

# AdPilot – Stage 9F: Complete Free Static Hosting Deployment Report

**Stage:** 9F — Complete Free Static Hosting Preparation & Deployment Handover  
**Date:** 2026-12-07  
**Budget:** ₹0 / $0  
**Deployment Executed Live:** **No — Stopped at Manual Cloudflare Authorization Step (Part 8 Compliant)**

---

## 1. Architecture After Deployment

```text
User Browser (HTTPS: https://<project>.pages.dev)
  ├── Static Application Shell (HTML, CSS, JS, favicon.svg, sw.js, _headers)
  │     └── Served by Cloudflare Pages Free (Static CDN only; connect-src 'self')
  │
  └── Local User Data Engine (100% On-Device)
        ├── Primary: User-Selected Laptop Folder via File System Access API (Chrome/Edge)
        ├── Fallback: Origin Private File System (OPFS) / IndexedDB (Firefox/Safari)
        └── Crypto: PBKDF2-HMAC-SHA256 (210k/50k) + AES-256-GCM + Non-Extractable DEKs
```

- **External Databases / Cloud Storage:** **None** (Zero Neon, zero Supabase, zero Render DB, zero S3/R2).
- **Production Backend Servers:** **None** (FastAPI in `backend/` is preserved strictly as legacy/local reference and regression-tested, not deployed).

---

## 2. Hosting Provider & Free-Tier Requirements

- **Selected Provider:** **Cloudflare Pages (Free Plan)**
- **Cost:** **₹0 / $0 per month**
- **Free-Tier Allowances:** Unlimited static bandwidth & static requests, 500 builds/month, 1 concurrent build, automatic HTTPS (mandatory for Web Crypto, File System Access API, and Service Workers), zero credit card required for static Pages hosting.

---

## 3. Build & Deployment Configuration

Configured and verified directly in repository files:
- **Root Directory:** `frontend`
- **Build Command:** `npm run build`
- **Build Output Directory:** `dist` (`frontend/dist/`)
- **Vite Config ([`frontend/vite.config.js`](../frontend/vite.config.js)):** `base: "/"`, `outDir: "dist"`, `emptyOutDir: true`, and safe Vitest local `jsdom` check preventing sandbox `EPERM` warnings.
- **Router ([`frontend/src/router/index.js`](../frontend/src/router/index.js)):** `createWebHistory(import.meta.env.BASE_URL)` supporting root domains (`https://example.com/`) and `*.pages.dev` subdomains cleanly across all 11 routes (`/login`, `/register`, `/forgot-password`, `/reset-password`, `/`, `/campaigns`, `/analytics`, `/optimizer`, `/reports`, `/alerts`, `/settings`).
- **SPA Routing Fallback:** Verified `frontend/public/404.html` is absent so Cloudflare Pages serves `/index.html` natively for deep SPA route refreshes.
- **Security Headers & Cache Control ([`frontend/public/_headers`](../frontend/public/_headers) -> `dist/_headers`):**
  - Enforces `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`, and strict CSP (`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'`).
  - Sets `Cache-Control: no-cache, no-store, must-revalidate` on `/sw.js` and `public, max-age=31536000, immutable` on `/assets/*`.
- **Environment Files ([`frontend/.env.example`](../frontend/.env.example)):** Requires zero API secrets or backend URLs for static deployment.

---

## 4. Privacy Audit

Verified across `frontend/src/`, `frontend/dist/`, and automated tests:
1. **Zero User Data Sent:** Account info, passwords, password hashes, lookup digests, encryption keys, campaigns, budgets, analytics, reports, settings, and `.adpilot.json` backups never leave the user's device.
2. **Zero External API Calls:** Recursive scan of `frontend/src/` returned zero `fetch()`, `XMLHttpRequest`, `sendBeacon`, `WebSocket`, or external `<a>` tags (`AdPilotLogo.vue` SVG `xmlns` namespace only). Compiled `frontend/dist/` scan for `localhost:8000`, `/api/v1/auth`, `/api/v1/campaigns`, `/api/v1/analytics`, `/api/v1/reports`, `VITE_API_BASE_URL`, `AUTH_SECRET_KEY`, `SMTP_PASSWORD`, and `MSSQL_` returned **`0` matches**.
3. **Zero Tracking:** No Google Analytics, Sentry, telemetry scripts, or external Google Fonts imports exist.
4. **Honest Hosting Metadata Disclosure:** Static hosting (Cloudflare Pages CDN) inherently receives ordinary HTTP transport metadata (client IP address, TLS/HTTP request paths for static assets, User-Agent) when serving the frontend bundle. **AdPilot never sends account or campaign data in those requests**, and does not falsely claim network-level anonymity.

---

## 5. Local Data Architecture & Multi-User Isolation Verification

- Every account gets its own isolated encrypted directory (`AdPilot/Accounts/user_account_XXX/`) with a per-folder salted lookup key (`workspace.json` + PBKDF2-SHA256 `lookup_digest`), or completely separate laptop folders per user.
- Stage 9F automated test ([`frontend/tests/stage9fDeployment.spec.js`](../frontend/tests/stage9fDeployment.spec.js)) exercised the full **10-step User A / User B separate-folder journey** using isolated `FileSystemDirectoryHandle` mocks (`UserA_Laptop` & `UserB_Laptop`):
  - User A registered, selected `UserA_Laptop`, created a campaign + metric, logged out -> session/keys cleared.
  - User B registered in `UserB_Laptop`, saw `0` campaigns from User A, created User B's own campaign, logged out.
  - User A returned to `UserA_Laptop`, signed back in, and recovered only User A's campaign & analytics (`$240.00` spend), with `fetch` never called.

---

## 6. Offline Support

- [`frontend/public/sw.js`](../frontend/public/sw.js) (copied to `frontend/dist/sw.js`, registered cleanly in [`main.js`](../frontend/src/main.js) for `import.meta.env.PROD` at `${import.meta.env.BASE_URL}sw.js`):
  - Caches static application shell and `/assets/*` files only.
  - Refuses non-`GET`, cross-origin requests, `/api/*`, `.adpilot.json`, `account.json`, `profile.json`, `settings.json`, `campaign.json`, `analytics.json`, `budget.json`, `alerts.json`, `registry.json`, and `workspace.json`.
  - Deletes only older `adpilot-shell-*` HTTP caches on activation; never touches IndexedDB, OPFS, FileSystem handles, or laptop folders.

---

## 7. Browser Compatibility

- **Chrome / Edge (Desktop, HTTPS / `localhost`):** Full File System Access API laptop folder storage + Web Crypto + Service Worker.
- **Firefox / Safari:** Origin Private File System (OPFS) or IndexedDB browser-private fallback with clear transparency banners distinguishing browser storage from a user-selected laptop folder.

---

## 8. Tests & Exact Results (Run After All Code/Config Edits)

| Verification Command | Result | Exact Counts / Notes | Exit Code |
|---|---|---|---|
| `cd frontend; npm test` | **PASSED** | **`11` test files, `38/38` tests passed** (including `stage9fDeployment.spec.js` `2/2`, `securityHardening.spec.js` `5/5`, `localFirst.spec.js` `8/8`) | `0` |
| `cd frontend; npm run build` | **PASSED** | `1815` modules -> `dist/index.html`, `dist/sw.js`, `dist/_headers`, `dist/favicon.svg`, `dist/assets/*.js` (`526.03 kB`), `dist/assets/*.css` (`59.09 kB`) | `0` |
| `.\backend\.venv\Scripts\python.exe -m pytest backend\tests` | **PASSED** | **`64 passed`** (`1` Starlette deprecation warning) | `0` |
| Secret & Backend URL Scan (`frontend/dist/`) | **PASSED** | **`0` matches** for `localhost:8000`, `/api/v1/*`, `AUTH_SECRET_KEY`, `SMTP_PASSWORD`, `MSSQL_` | `0` |
| Database & Backup Preservation Check | **PASSED** | `backend/data/adpilot_dev.db` (`167,936` bytes, `07-12-2026 5.59.17 AM`) and `backend/backups/` untouched | `0` |
| Live GUI Chrome/Edge Walkthrough | **BLOCKED / NOT TESTED** | Host Chrome `DevToolsActivePort` missing & no Cloudflare auth/Playwright installed; manual live check recommended post-deploy or pre-publish | — |

---

## 9. Deployment Execution Check & Manual Cloudflare Pages Steps

- **Deployment Authorization Check:**
  - `list_plugin_accounts`: No signed-in plugin accounts.
  - `wrangler` CLI: Not installed (`Get-Command wrangler` empty).
  - `CLOUDFLARE_API_TOKEN`: `False`.
- **Result:** Live deployment was **BLOCKED at manual authorization** (per Part 8 rules: do not request tokens/passwords in chat or create unauthorized accounts). **No website URL exists yet.**

### Exact Manual Cloudflare Pages Deployment Steps (₹0 Free Tier)

1. Commit and push the repository cleanly to your GitHub or GitLab repository (`.env` and `backend/data/` are already ignored in `.gitignore`).
2. Log in to **https://dash.cloudflare.com** (no credit card required for Pages static sites).
3. Navigate to **Workers & Pages -> Create -> Pages -> Connect to Git** and authorize read access to your AdPilot repository.
4. Enter exact configuration:
   - **Production branch:** `main` (or active branch)
   - **Root directory:** `frontend`
   - **Build command:** `npm run build`
   - **Build output directory:** `dist`
5. Under **Environment variables**, add only `NODE_VERSION = 22` if needed (add **zero** secrets, **zero** `VITE_API_BASE_URL`, **zero** databases).
6. Click **Save and Deploy** (remain strictly on the **Free** plan).
7. Once deployed at `https://<your-project>.pages.dev`:
   - Open DevTools -> Application -> Service Workers & Network -> confirm `sw.js` registers cleanly, `_headers` CSP applies, and zero requests go to external APIs.
   - Perform the 5-minute manual Chrome/Edge live check: `/register` -> select test laptop folder -> create campaign -> log metric -> refresh (`F5`) -> edit campaign -> export encrypted `.adpilot.json` backup -> log out -> test User B isolation -> verify offline reload after first load.

---

## 10. Part 10 Acceptance Criteria Status

1. Static production build succeeds: **PASSED** (`npm run build`, exit `0`)
2. All existing tests pass: **PASSED** (`38/38` Vitest, `64/64` Pytest, exit `0`)
3. No external user-data database used: **PASSED**
4. No cloud storage used for account/campaign data: **PASSED**
5. User data remains local: **PASSED** (automated; live Chrome UI dialog pending manual check)
6. Account isolation works: **PASSED** (`stage9fDeployment.spec.js` & `localFirst.spec.js`)
7. Backup encryption works: **PASSED** (`securityHardening.spec.js`)
8. Service Worker is correctly configured: **PASSED** (`sw.js`, `main.js`, `dist/sw.js`)
9. SPA routes work: **PASSED** (`router/index.js`, no `404.html` override in `dist/`)
10. No secrets exposed: **PASSED** (`0` matches in `dist/` and `public/`)
11. Free hosting configuration ready: **PASSED** (`_headers`, `vite.config.js`, `README.md`)
12. Deployment status honestly reported: **PASSED** (Not yet published — awaiting manual Cloudflare Pages connection)

# AdPilot – AI-Powered Advertising Campaign Management & Budget Optimizer

AdPilot is a **local-first, privacy-preserving** advertising campaign management web application for organizing cross-platform campaigns across **Google Ads**, **Instagram**, and **YouTube**, evaluating campaign metrics, detecting budget and efficiency risks, generating explainable rule-based budget allocation recommendations, and exporting RFC-4180 CSV reports.

> **Local-First Privacy Guarantee:** AdPilot runs purely as a static Vue 3 application. Every user's account credentials, settings, campaigns, analytics, alerts, reports, and encrypted backups live **solely on that user's own device** (inside their chosen laptop folder or browser-private storage fallback). No external account database, cloud storage, or tracking endpoint is used.

> **Simulation & Safety Notice:** AdPilot operates on local recorded/simulated metrics (`is_simulated`) and deterministic rule-based heuristics. It does not connect to live Google Ads, Meta/Instagram, or YouTube ad platform APIs, and the **Smart Budget Optimizer never modifies campaign budgets automatically**.

---

## 1. Problem Statement & Objectives

Performance marketers and independent advertisers often juggle campaign budgets, clicks, conversions, and platform pacing across disconnected spreadsheets without wanting to upload sensitive campaign metrics to third-party SaaS servers.

AdPilot solves this by combining:
- Centralized CRUD campaign management (`draft`, `active`, `paused`, `completed`) with validation (`daily_budget <= total_budget`, `end_date >= start_date`).
- Deterministic advertising KPI calculations (`CTR`, `CPC`, `CPA`, `Conversion Rate`, `Budget Utilization`, and `ROAS` only when valid revenue and spend exist).
- Transparent `0–100` performance scoring and budget reallocation recommendations strictly capped at existing total budget.
- Rule-based smart alerts across 7 rules (`budget_exhausted`, `overspend`, `high_spend_low_conversions`, `low_ctr`, `high_cpa`, `ending_soon`, `no_performance_data`).
- Full local-first device storage encrypted with **Web Crypto API (PBKDF2-HMAC-SHA256 + AES-256-GCM)** at zero hosting cost (`₹0`).

---

## 2. How Local User Storage Works

By default, AdPilot automatically initializes **Browser IndexedDB (`adpilot_local_vfs_db`)** as its primary persistent local storage mechanism so new users can register and sign in immediately on any modern desktop or mobile browser. Optionally, users on Chrome or Edge desktop can also connect a dedicated folder on their laptop using the **File System Access API** (`window.showDirectoryPicker`). Both modes use the exact same storage abstraction layer (`fsDriver.js` + `localRepository.js`) with **strict per-account and per-campaign isolation**:

```text
AdPilot/
  workspace.json                # Per-folder random 32-byte lookup salt (lookup_version: 2)
  registry.json                 # Non-sensitive opaque account_id + stretched lookup_digest index
  Accounts/
    user_account_001/           # Safe opaque ID (never raw unsanitized emails)
      account.json              # PBKDF2-SHA256 (210k) password/recovery hashes + wrapped DEKs + encrypted identity
      profile.json              # AES-256-GCM encrypted user profile
      settings.json             # AES-256-GCM encrypted display preferences, thresholds & platform catalog
      campaigns/
        campaign_001/
          campaign.json         # AES-256-GCM encrypted campaign metadata
          analytics.json        # AES-256-GCM encrypted daily performance metrics
          budget.json           # AES-256-GCM encrypted budget snapshot & recommendation
          alerts.json           # AES-256-GCM encrypted alerts & read state
          reports/
            summary.json        # AES-256-GCM encrypted campaign report snapshot
      exports/                  # Saved CSV report exports
      backups/                  # Encrypted .adpilot.json backup files
    user_account_002/           # Strictly isolated second account folder
      ...
```

- **Primary Browser IndexedDB Storage:** Enabled automatically on startup so campaigns, budgets, analytics, settings, and encrypted keys persist across page refreshes and browser restarts. Accounts and data created in browser IndexedDB belong strictly to **this browser installation on your laptop** and do not sync across devices.
- **Optional Laptop Folder & OPFS Fallback:** Desktop Chrome/Edge users may optionally connect a real disk folder via **Settings -> Optional Laptop Folder**, while browsers where IndexedDB is restricted attempt **Origin Private File System (OPFS)** fallback cleanly with clear error feedback. Export encrypted `.adpilot.json` backups regularly to protect your data.
- **Session Unlock & Refresh Behavior:** Active workspace keys (`extractable: false`) stay bound to the active tab session (`sessionStorage` nonce + IndexedDB `CryptoKey` vault) so `F5` refreshes stay signed in seamlessly while closing the browser locks the workspace and prompts for your password on reopen.

---

## 3. Privacy & Security Model

- **Zero External User-Data Transmission:** No account information, passwords, password hashes, lookup digests, encryption keys, campaigns, budgets, analytics, reports, settings, or backups are sent to any developer server or cloud database (`LOCAL_FIRST_MODE = true` in [`client.js`](frontend/src/api/client.js), enforced in browser by `Content-Security-Policy: connect-src 'self'` in [`_headers`](frontend/public/_headers)).
- **At-Rest Encryption:** All profile, settings, and campaign files are encrypted with **AES-256-GCM** using random 96-bit IVs and a 256-bit workspace DEK wrapped via **PBKDF2-HMAC-SHA256 (210,000 iterations)** from the user's password and offline Local Recovery Key.
- **Honest Hosting Metadata Note:** Static hosting providers (such as Cloudflare Pages) still receive ordinary HTTP website access metadata (IP address, User-Agent, TLS handshake, requested static asset paths like `/index.html`) when serving application files. AdPilot's static host never receives your local account or campaign data.
- **App-Shell-Only Offline Caching:** [`sw.js`](frontend/public/sw.js) caches static UI shell files only (`./`, `./index.html`, `./favicon.svg`, `/assets/*`) so a previously loaded site can reopen offline; it explicitly blocks caching `/api/*` or any user JSON/backup files and never touches user folders or IndexedDB on app updates.

---

## 4. Backup, Restore & Offline Recovery

- **Export Encrypted Account Backup:** Open **Settings -> Encrypted Backup & Restore**, enter a dedicated backup encryption password (`min 8` characters), and click **Export Encrypted Account Backup**. AdPilot writes an AES-256-GCM encrypted `.adpilot.json` (`adpilot-encrypted-backup-v1`) file to your account's `backups/` folder and downloads a copy to your device.
- **Export Encrypted Campaign Backup:** Click the download icon on any campaign row in **Campaigns** and supply an encryption password (`min 8` characters).
- **Validate & Restore Backup:** Select any `.adpilot.json` file under **Import Backup File (.json)** in **Settings**. Encrypted backups prompt for the backup password, verify AES-GCM authentication and inner `SHA-256` checksum integrity, preview campaign & metric counts, skip duplicates safely by default, and restore into new isolated campaign folders after explicit confirmation. (Legacy Stage 9C unencrypted backups remain importable with an explicit warning badge.)
- **Offline Account Recovery:** During registration you receive a one-time **Local Recovery Key** (`ADPILOT-XXXX-XXXX-XXXX-XXXX`). If you forget your password, use **Forgot Password** -> select your `AdPilot` folder + email + Recovery Key to reset your password offline without losing campaigns. *(Because nothing is uploaded to servers, losing your local folder/backups without a recovery key makes encrypted data unrecoverable.)*

---

## 5. Browser Compatibility

| Browser | Primary Local Storage Mode | Optional Disk Mode |
|---|---|---|
| **Google Chrome / Microsoft Edge / Firefox / Safari (HTTPS or `localhost`)** | **Browser IndexedDB Storage** (Primary Default) | Chrome/Edge desktop also support **File System Access API** (optional user-selected laptop folder). |
| **Restricted / Private Modes where IndexedDB is Blocked** | **OPFS Fallback** or explicit error notice | Export encrypted `.adpilot.json` backups regularly; clearing site data removes browser-local accounts. |

---

## 6. Local Development Instructions (Windows PowerShell 5.1)

**Requirements:** Node.js (`v20+` / `v24+`), Windows PowerShell 5.1. No cloud accounts, Docker, or WSL required.

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in Chrome or Edge.

### Running Tests & Production Build

```powershell
# Frontend unit & integration suites (Vitest)
cd frontend
npm test

# Frontend static production bundle (emits frontend/dist/)
npm run build

# Preview production bundle locally (includes _headers & Service Worker build output)
npm run preview -- --port 5173
```

### Legacy Reference Backend (Optional — Not Required for Static Hosting)

The `backend/` folder (`Python 3.13 + FastAPI + SQLAlchemy + Alembic + SQLite/MSSQL`) is preserved untouched as local development reference alongside its automated Pytest suite:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests
```

---

## 7. Free Static Deployment Instructions (Cloudflare Pages — ₹0/month)

AdPilot deploys cleanly on **Cloudflare Pages Free Plan** (zero credit card required, unlimited static bandwidth/requests, automatic HTTPS required for Web Crypto & File System Access API):

1. Push the repository cleanly to GitHub/GitLab (verify `.env` and `backend/data/` remain gitignored).
2. Sign in to **Cloudflare Dashboard -> Workers & Pages -> Create -> Pages -> Connect to Git**.
3. Configure exact build settings:
   - **Framework preset:** `None` (or Vite)
   - **Root directory:** `frontend`
   - **Build command:** `npm run build`
   - **Build output directory:** `dist`
   - **Node version environment variable (if needed):** `NODE_VERSION = 22`
   - **Secret/DB Environment Variables:** None required. Do **not** attach any database or `VITE_API_BASE_URL`.
4. Click **Save and Deploy**. Cloudflare Pages builds `frontend/dist/` including `index.html`, `favicon.svg`, `sw.js`, `_headers` (strict CSP & security headers), and native SPA fallback routing.

---

## 8. Technology Stack & Project Structure

| Layer | Technology |
|---|---|
| **Frontend & UI** | Vue 3 (Composition API), Vue Router 4 (`base: "/"`), Vite 6, Chart.js (`vue-chartjs`), `lucide-vue-next` |
| **Local Security & Storage** | Web Crypto API (`PBKDF2-SHA256`, `AES-256-GCM`), File System Access API, OPFS, IndexedDB, App-Shell Service Worker (`sw.js`) |
| **Legacy Backend (Reference)** | Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, SQLite / SQL Server |
| **Testing** | Vitest + Vue Test Utils + jsdom (Frontend), Pytest + HTTPX (Legacy Backend) |

---

## 9. Documentation Index

- [Architecture Guide](docs/ARCHITECTURE.md)
- [Database Guide (Legacy Backend)](docs/DATABASE.md)
- [API Documentation (Legacy Backend)](docs/API_DOCUMENTATION.md)
- [Security Audit & Guidelines](docs/SECURITY.md)
- [Testing Guide](docs/TESTING.md)
- [User Guide](docs/USER_GUIDE.md)
- [Deployment Preparation Guide](docs/DEPLOYMENT_GUIDE.md)
- [Project Report](docs/PROJECT_REPORT.md)
- [Final Acceptance Report](docs/FINAL_ACCEPTANCE_REPORT.md)
- [Demo Walkthrough & Script](docs/DEMO_WALKTHROUGH.md)
- [Interview Project Explanation](docs/INTERVIEW_PROJECT_EXPLANATION.md)
- [Account Reset & Password Recovery Report](docs/ACCOUNT_RESET_AND_PASSWORD_RECOVERY_REPORT.md)
- [Stage 9A Local Verification Report](docs/STAGE_9A_LOCAL_VERIFICATION_REPORT.md)
- [Free Deployment Research & Compatibility Audit](docs/FREE_DEPLOYMENT_RESEARCH.md)
- [Recommended Free Deployment Architecture](docs/DEPLOYMENT_ARCHITECTURE.md)
- [Production Environment Checklist](docs/PRODUCTION_ENVIRONMENT_CHECKLIST.md)
- [16-Step Deployment Roadmap](docs/DEPLOYMENT_ROADMAP.md)
- [Stage 9C Local-First Storage & Free Static Deployment Report](docs/STAGE_9C_LOCAL_FIRST_STORAGE_REPORT.md)
- [Stage 9D Final Local Storage & Pre-Deployment Verification Report](docs/STAGE_9D_BROWSER_VERIFICATION_REPORT.md)
- [Stage 9E Final Security Hardening Report](docs/STAGE_9E_SECURITY_HARDENING_REPORT.md)
- [Stage 9F Complete Free Static Hosting Deployment Report](docs/STAGE_9F_FREE_DEPLOYMENT_REPORT.md)

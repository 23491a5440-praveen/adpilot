# AdPilot – Stage 9C: Free Static Deployment & Local-First Storage Architecture Report

**Stage:** 9C — Local-First Storage Architecture + Free Static Hosting Preparation  
**Audit & Implementation Date:** 2026-12-07  
**Budget:** ₹0 / $0 (Zero external databases, zero cloud object storage, zero paid APIs)  
**Deployment Executed:** No (Held for user review & approval)

---

## Status Classification Key

- **IMPLEMENTED AND TESTED:** Built in codebase and verified through automated tests or build verification in this stage.
- **IMPLEMENTED BUT NOT TESTED:** Built in codebase using standard Web APIs, not executed inside a live GUI browser interactive session (`window.showDirectoryPicker` OS dialog / Safari/Firefox manual browser verification).
- **NOT IMPLEMENTED:** Intentionally out of scope or deferred until user approval (e.g., Service Worker offline PWA caching, live static deployment).
- **BLOCKED:** Encountered environmental constraints noted explicitly.

---

## 1. Existing Architecture Findings

Inspection of the existing AdPilot repository before Stage 9C confirmed:
- **Frontend (`frontend/`)**: Vue 3 (`^3.5.13`), Vue Router (`^4.6.5`), Chart.js (`^4.6.2` + `vue-chartjs`), `lucide-vue-next`, and Vite (`^6.0.3`). All views and components communicated exclusively through `frontend/src/api/*.js` (`auth.js`, `campaigns.js`, `analytics.js`, `optimizer.js`, `alerts.js`, `reports.js`, `settings.js`, `health.js`).
- **Previous Persistence Dependency**: `frontend/src/api/client.js` sent user credentials, campaigns, metrics, alerts, reports, and settings over `fetch()` to `VITE_API_BASE_URL` (`FastAPI` + `SQLite` / `MSSQL` + `backend/data/app_settings.json`).
- **Pre-Existing Baseline**: `8` frontend test files (`27` tests passing), `64` backend Pytest tests passing, and existing SQLite DB (`backend/data/adpilot_dev.db`) preserved untouched.

---

## 2. New Local-First Architecture

**Classification:** **IMPLEMENTED AND TESTED**

- **Zero External User-Data Server:** Every frontend feature now executes locally in the browser against files stored on the user's device inside their chosen folder (`AdPilot/`).
- **Core Local-First Modules Created (`frontend/src/local/`):**
  - [`crypto.js`](../frontend/src/local/crypto.js): Web Crypto PBKDF2-HMAC-SHA256 hashing & KDF, AES-256-GCM encryption/decryption, SHA-256 checksums, and recovery key generation.
  - [`fsDriver.js`](../frontend/src/local/fsDriver.js): Unified directory/file driver supporting `fs_access` (File System Access API), `opfs` (Origin Private File System fallback), `idb` (IndexedDB fallback), and `memory` (headless testing).
  - [`storageStore.js`](../frontend/src/local/storageStore.js): Reactive permission state (`granted`, `prompt`, `denied`, `needs_selection`), IndexedDB handle persistence, reconnect triggers, fallback transparency, and session-scoped encryption key storage (`sessionStorage`).
  - [`analyticsEngine.js`](../frontend/src/local/analyticsEngine.js): Pure JavaScript implementation of CTR, CPC, CPA, Conversion Rate, Budget Utilization, ROAS, 0–100 Performance Scoring, budget reallocation optimizer, 7 smart alert rules, and RFC-4180 CSV builders.
  - [`localRepository.js`](../frontend/src/local/localRepository.js): Isolated per-account & per-campaign folder CRUD, encrypted JSON persistence, non-destructive missing/corrupted file handling, backup export, and validated restore.
- **Permission & Session Guard Component:**
  - [`LocalStorageGuard.vue`](../frontend/src/components/local/LocalStorageGuard.vue) inside [`MainLayout.vue`](../frontend/src/components/layout/MainLayout.vue) handles permission reconnect prompts, post-reopen workspace unlock prompts, fallback notices, one-time recovery key reminders, and corruption warnings.

---

## 3. Account Folder Creation Process

**Classification:** **IMPLEMENTED AND TESTED**

1. **Privacy Disclosure (`RegisterView.vue`)**: Displays the exact notice explaining that AdPilot stores account and campaign data locally on the user's device without uploading to cloud databases.
2. **Folder Selection (`storageStore.selectLaptopFolder()`)**: Invokes `window.showDirectoryPicker({ id: "adpilot-local-workspace", mode: "readwrite", startIn: "documents" })` (or transparent OPFS/IndexedDB fallback if unsupported).
3. **Root & Account Directory Provisioning (`localRepository.registerLocalAccount()`)**:
   - Uses selected folder directly if named `AdPilot`, or creates `AdPilot/`.
   - Allocates a safe opaque monotonic identifier (`user_account_001`, `user_account_002`, ...) after verifying `Accounts/<id>` does not already exist — **never** uses unsanitized email addresses as folder names and never overwrites existing account folders.
   - Automatically writes:
     ```text
     AdPilot/
       registry.json
       Accounts/
         user_account_001/
           account.json       (email_hash + PBKDF2 password_hash + PBKDF2 recovery_hash + wrapped DEKs + encrypted identity)
           profile.json       (AES-256-GCM encrypted user profile)
           settings.json      (AES-256-GCM encrypted preferences, thresholds & platform catalog)
           campaigns/
           exports/
           backups/
     ```

---

## 4. Campaign Folder Creation Process

**Classification:** **IMPLEMENTED AND TESTED**

When a user creates a campaign via [`CampaignFormModal.vue`](../frontend/src/components/campaigns/CampaignFormModal.vue) or `createLocalCampaign()`:
1. Generates unique monotonic numeric ID (`1`, `2`, ...) and isolated campaign folder (`campaign_001`, `campaign_002`, ...) inside `AdPilot/Accounts/<account_id>/campaigns/`, verifying no existing folder collision.
2. Creates and encrypts all required local campaign artifacts:
   - `campaign.json` — Campaign metadata, budget, schedule, platform, status (encrypted via AES-256-GCM).
   - `analytics.json` — Recorded daily metrics array (`addCampaignMetric()` logs new entries into `analytics.json`).
   - `budget.json` — Budget utilization snapshot and latest optimizer recommendation.
   - `alerts.json` — Evaluated campaign alerts across all 7 rules + read states.
   - `reports/summary.json` — Generated per-campaign performance summary snapshot.
3. Edits update `campaign.json` and re-sync `budget.json`, `alerts.json`, and `reports/summary.json`; deletions remove **only** the targeted `campaigns/campaign_XXX/` folder; account data remains strictly isolated per authenticated folder.

---

## 5. Authentication Changes

**Classification:** **IMPLEMENTED AND TESTED**

- **Local Registration (`registerUser`)**: Hashes password with PBKDF2-HMAC-SHA256 (`210,000` iterations, random 16-byte salt), wraps random 256-bit workspace DEK twice (password + generated **Local Recovery Key** `ADPILOT-XXXX-XXXX-XXXX-XXXX`), and shows recovery key confirmation before entering the dashboard.
- **Local Login (`loginUser`)**: Looks up normalized email via SHA-256 `email_hash` in `registry.json` (with non-destructive scan fallback across `Accounts/*`), verifies PBKDF2 password hash using constant-time comparison, unwraps DEK, decrypts profile, and creates a `local-session` token + session-scoped key.
- **Logout (`logoutUser`)**: Clears `authStore` session state and removes the active DEK from memory and `sessionStorage`.
- **Offline Account Recovery (`ForgotPasswordView.vue` / `ResetPasswordView.vue` / `recoverLocalAccountWithKey`)**: Resets account password and re-wraps DEK strictly offline using the user's connected `AdPilot` folder + Email + Local Recovery Key — zero external emails or servers. Clearly warns users that losing their local folder/backups without a recovery key makes encrypted data unrecoverable.
- **Recovery Key Rotation (`SettingsView.vue`)**: Authenticated users can rotate their Local Recovery Key after re-verifying their current password (`IMPLEMENTED AND TESTED` repository logic; rotation UI wired cleanly in Settings).

---

## 6. Encryption Implementation Status

**Classification:** **IMPLEMENTED AND TESTED**

- **Key Derivation & Password Hashing:** Native Web Crypto API `PBKDF2-HMAC-SHA256` with `210,000` iterations and unique random 16-byte salts (`crypto.getRandomValues`). Verified zero plaintext passwords stored in `account.json` or anywhere on disk.
- **Workspace Payload Encryption:** Native Web Crypto `AES-256-GCM` with unique random 12-byte IV per write (`format: "adpilot-encrypted-v1"`).
- **Encrypted Files Verified by Automated Tests:** `profile.json`, `settings.json`, `account.json` (`encrypted_identity`), `campaign.json`, `analytics.json`, `budget.json`, `alerts.json`, `reports/summary.json`. Raw JSON on disk was inspected in Vitest to confirm campaign names, emails, and passwords do not appear in plaintext.

---

## 7. Browser Compatibility

| Storage Mechanism | Supported Browsers | Behavior & Fallback Disclosure | Status |
|---|---|---|---|
| **File System Access API (`showDirectoryPicker`)** | Chromium Desktop (Chrome 86+, Edge 86+, Opera) over HTTPS / `localhost` | Real laptop folder selection (`AdPilot/Accounts/...`), persistent IndexedDB directory handle, explicit `queryPermission`/`requestPermission` handling | **IMPLEMENTED AND TESTED** (with realistic `FileSystemDirectoryHandle` mock in Vitest) / **IMPLEMENTED BUT NOT TESTED** (live OS dialog interaction in GUI Chrome) |
| **Origin Private File System (`opfs` fallback)** | Firefox 111+, Safari 15.2+, modern mobile browsers | Sandbox browser-managed virtual filesystem; transparently labeled `"Browser Private Storage (OPFS Fallback)"` (never falsely presented as a laptop folder) | **IMPLEMENTED BUT NOT TESTED** (in live Firefox/Safari runtime) |
| **IndexedDB Virtual Tree (`idb` fallback)** | Universal fallback when OPFS & File System API are unavailable | Stores JSON tree inside `adpilot_local_vfs_db`; transparently labeled `"Browser Storage (IndexedDB Fallback)"` | **IMPLEMENTED AND TESTED** (virtual tree logic tested; live browser IDB quota behavior untested) |

---

## 8. Offline Functionality Status

- **Offline Data Operations (After App Loaded):** **IMPLEMENTED AND TESTED** — Registration, login, campaign CRUD, metric logging, analytics, budget optimizer, smart alerts, CSV export, backup export/restore, and local password recovery execute with zero network requests (`fetch` stub asserted `not.toHaveBeenCalled()`).
- **Cold Offline Boot (PWA / Service Worker Cache When Server Unreachable):** **NOT IMPLEMENTED** — No Vite PWA plugin or custom `service-worker.js` was installed (`Do not install new dependencies without approval`). Opening a hosted URL from scratch still requires initial browser load or local `vite preview` static serving; once loaded, no external data network is used.

---

## 9. External Data Transmission Audit

**Classification:** **IMPLEMENTED AND TESTED**

Audited all modules in `frontend/src/api/`:
- [`client.js`](../frontend/src/api/client.js): Enforces `LOCAL_FIRST_MODE = true`; `apiRequest()` immediately rejects any external HTTP API attempt.
- [`auth.js`](../frontend/src/api/auth.js), [`campaigns.js`](../frontend/src/api/campaigns.js), [`analytics.js`](../frontend/src/api/analytics.js), [`optimizer.js`](../frontend/src/api/optimizer.js), [`alerts.js`](../frontend/src/api/alerts.js), [`reports.js`](../frontend/src/api/reports.js), [`settings.js`](../frontend/src/api/settings.js), [`health.js`](../frontend/src/api/health.js), [`backup.js`](../frontend/src/api/backup.js): All route directly to `frontend/src/local/*` — zero `fetch()` calls anywhere in runtime user workflows.
- **Production Bundle Audit (`frontend/dist/assets/*.js`)**: String scan for `localhost:8000`, `/api/v1/auth`, and `/api/v1/campaigns` returned **`0` matches**.
- **Test Network Assertions**: All 31 Vitest tests stub `globalThis.fetch` and assert `expect(fetch).not.toHaveBeenCalled()`.

---

## 10. Backup and Restore Implementation

**Classification:** **IMPLEMENTED AND TESTED**

- **Complete Account Export (`downloadAccountBackup`):** Exports `adpilot-account-backup-v1` JSON containing `profile`, `settings`, `campaigns`, `metrics`, `alerts`, and a `checksum_sha256` digest; writes a timestamped copy inside `Accounts/<id>/backups/` and downloads `.adpilot.json` to the user's laptop.
- **Single Campaign Export (`downloadCampaignBackup`):** Exports `adpilot-campaign-backup-v1` JSON with SHA-256 checksum (`backups/` + browser download).
- **Validation & Anti-Overwrite Restore (`validateBackupText` + `restoreValidatedBackup`):** Parses JSON, validates schema fields and SHA-256 checksum integrity (rejects tampered backups), previews campaign & metric counts in [`SettingsView.vue`](../frontend/src/views/SettingsView.vue), requires explicit confirmation checkbox, skips duplicate signatures by default, and restores campaigns into new isolated folders without clobbering existing account data.

---

## 11. Backend Functionality Retained or Removed

- **Preserved Backend (`backend/`):** Left completely untouched (zero deletions, zero DB resets, `adpilot_dev.db` preserved, all `64` backend Pytest tests remain green) per Stage 9C safety rules.
- **Frontend Migration Status:** All 9 frontend API modules have been cleanly decoupled from FastAPI endpoints and replaced by client-side local-first equivalents (`analyticsEngine.js`, `localRepository.js`, `crypto.js`).
- **Safe Decommissioning Plan for Static Deployment:** Because the Vue/Vite frontend now operates 100% independently as a static bundle (`frontend/dist/`), FastAPI hosting (Render) and cloud DB hosting (Neon/MSSQL) are **no longer required** for Stage 9C local-first deployment. `backend/` can remain in the repository strictly as reference/legacy local server code or be archived cleanly later without affecting static frontend builds.

---

## 12. Tests Executed and Exact Results

1. **Frontend Vitest Suite (`node ./node_modules/vitest/vitest.mjs run` in `frontend/`):**
   - **Result:** **`9 passed (9)` test files, `31 passed (31)` tests** across:
     - `tests/localFirst.spec.js` (`8/8` passed — HTTP block, safe folder creation & encryption, multi-account isolation, `FileSystemDirectoryHandle` permission revocation/reconnect & browser reopen unlock, permission `AbortError` handling, wrong password + local recovery key reset, corrupted/missing JSON tolerance, backup export/tamper rejection/restore).
     - `tests/auth.spec.js` (`7/7` passed)
     - `tests/campaigns.spec.js` (`4/4` passed)
     - `tests/dashboard.spec.js` (`3/3` passed)
     - `tests/analytics.spec.js` (`3/3` passed)
     - `tests/alerts.spec.js` (`2/2` passed)
     - `tests/reports.spec.js` (`2/2` passed)
     - `tests/optimizer.spec.js` (`1/1` passed)
     - `tests/settings.spec.js` (`1/1` passed)
   - *Environment note:* Vitest preflight printed a non-blocking sandbox warning (`EPERM` reading parent `C:\Users\prave\package.json`) while executing all 31 tests in `frontend/` (`EXIT=1` on sandbox wrapper check despite `31 passed`).
2. **Production Static Build (`npm run build` in `frontend/`):**
   - **Result:** **PASSED** (`exit code 0`, `vite v6.4.6` transformed `1815` modules cleanly in `6.38s` -> `dist/index.html`, `dist/assets/*.css`, `dist/assets/*.js`).
   - Verified `0` references to `localhost:8000` or `/api/v1/*` inside `frontend/dist/assets/*.js`.
3. **Backend Regression Suite (`.\backend\.venv\Scripts\python.exe -m pytest backend\tests`):**
   - **Result:** **PASSED** (`64 passed, 1 warning in 10.12s`, `exit code 0`).
4. **Live GUI Browser Manual Walkthrough:** **IMPLEMENTED BUT NOT TESTED** interactively in desktop Chrome/Firefox/Safari (`showDirectoryPicker()` OS picker requires interactive human folder grant).

---

## 13. Known Limitations

- **File System Access API Browser Scope:** Direct laptop folder picking requires Chromium desktop browsers (Chrome/Edge) over HTTPS or `localhost`. Firefox and Safari automatically fall back to Origin Private File System (OPFS) or IndexedDB and display an explicit warning that browser storage differs from a laptop folder.
- **Browser Reopen Relock:** Because `DEK` is intentionally kept only in `sessionStorage` + memory (never written raw to `localStorage`), closing and reopening the browser requires entering the local password once to unlock the encrypted folder (plus a single click to re-grant folder permission if the browser reset handle permissions).
- **Simulated vs. Live Ad Platform APIs:** Still does not connect via OAuth to live Google Ads, Instagram, or YouTube APIs; users create/manage campaigns and log daily performance metrics locally via `Record Daily Metric`.
- **Unrecoverable Loss Without Recovery Key or Backup:** Because AdPilot sends nothing to external servers, losing the local folder/backups or losing both password and Local Recovery Key cannot be overridden remotely.
- **Vite Bundle Size Notice:** Combined `dist/assets/*.js` is `515.50 kB` (minified, `163.84 kB` gzip) because Chart.js and Local Crypto/Analytics run client-side.

---

## 14. Free Deployment Recommendation

With Stage 9C complete, AdPilot is now a **purely static single-page application (`frontend/dist/`)** requiring **zero backend server and zero cloud database** (`₹0/month`):

- **Primary Recommendation: Cloudflare Pages (Free)**
  - **Build root:** `frontend`
  - **Build command:** `npm run build`
  - **Output directory:** `dist`
  - **Cost:** **₹0** (unlimited static bandwidth & requests, `500` builds/month, automatic HTTPS required by Web Crypto & File System Access API, native SPA `index.html` routing fallback, zero credit card required).
- **Alternative Free Option: GitHub Pages (Free)**
  - **Cost:** **₹0** (suitable if repository is public and a `404.html` -> `index.html` SPA redirect copy or hash routing is added before publishing).

---

## 15. Remaining Manual Steps (Only When Ready to Publish Later)

1. Visually test the built app locally via `cd frontend; npm run preview` in **Chrome/Edge desktop** (verify clicking `Select Laptop Folder`, inspect `AdPilot/Accounts/user_account_001/` on disk in File Explorer, refresh & reopen browser tab, and export/import a `.adpilot.json` backup).
2. Create a free Cloudflare Pages account (no credit card) and connect your repository with root directory `frontend`, build command `npm run build`, output directory `dist` (no `VITE_API_BASE_URL` or external DB secrets needed).
3. Verify HTTPS live load on `*.pages.dev`, test `/register`, `/login`, `/forgot-password`, CSV download, and confirm zero network API requests in browser DevTools Network tab.

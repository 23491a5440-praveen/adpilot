# AdPilot – Stage 9E: Final Security Hardening Before Free Deployment Report

**Stage:** 9E — Pre-Deployment Security Hardening  
**Date:** 2026-12-07  
**Budget / Hosting Constraints:** ₹0 / $0, static hosting only, zero external databases, zero cloud user-data storage, zero new npm/Python packages installed  
**Deployment Executed:** No (Held pending approval for Stage 9F: Free Static Hosting Deployment)

---

## Status Classification Key

- **PASSED:** Implemented and verified directly via automated unit/component tests, recursive code audits, and build outputs after the final code edit.
- **FAILED:** Verification failed or missing capability confirmed.
- **NOT TESTED:** Cannot be verified cleanly inside automated jsdom/sandbox runners (e.g., interactive live Chrome Service Worker offline reload or Win32 OS folder picker).
- **BLOCKED:** Live Chrome DevTools interactive runner remains blocked until remote debugging (`DevToolsActivePort`) is enabled on the host browser.

---

## 1. Backup Encryption Status — **PASSED**

Previously (Stage 9C/9D), `.adpilot.json` backup files exported plaintext JSON. Stage 9E hardens all exports using native Web Crypto APIs ([`crypto.js`](../frontend/src/local/crypto.js), [`localRepository.js`](../frontend/src/local/localRepository.js), [`backup.js`](../frontend/src/api/backup.js)):

- **Algorithm & Key Derivation:** AES-256-GCM (`256`-bit key) derived from a user-supplied backup password (`min 8` characters) via **PBKDF2-HMAC-SHA256 (`210,000` iterations)**.
- **Randomness:** Every export generates a fresh random `16`-byte salt (`SALT_BYTES = 16`) and a fresh random `12`-byte IV (`IV_BYTES = 12`).
- **Envelope Format (`adpilot-encrypted-backup-v1`):** Exposes only minimum metadata (`format`, `backup_scope`, `exported_at`, `kdf`, `cipher`, `meta.source_account_id`, `meta.campaign_count`) alongside `ciphertext`. Passwords, encryption keys, emails, and campaign details are **never** written in plaintext.
- **UI Workflows:**
  - [`SettingsView.vue`](../frontend/src/views/SettingsView.vue): Encrypted full-account export requires a backup password (`>= 8` chars); encrypted imports display a decryption password prompt (`Decrypt & Validate Backup`), reject wrong backup passwords via AES-GCM tag verification, validate inner `checksum_sha256` + schema before previewing, and require confirmation while skipping duplicates by default.
  - [`CampaignsView.vue`](../frontend/src/views/CampaignsView.vue): Single-campaign export opens a password prompt modal before encrypting with AES-256-GCM.
- **Legacy Plaintext Backup Compatibility (`adpilot-account-backup-v1` / `adpilot-campaign-backup-v1`):** Preserved cleanly as a separate explicit import path flagged with `legacy_plaintext: true` and a prominent UI notice in `SettingsView.vue`, while validating `checksum_sha256` and rejecting all tampered backups.

---

## 2. Encryption-Key Handling — **PASSED**

Previously (Stage 9C/9D), raw base64 DEK bytes were written to `sessionStorage["adpilot_session_dek_b64"]`. Stage 9E eliminates Web Storage exposure of raw keys ([`crypto.js`](../frontend/src/local/crypto.js), [`storageStore.js`](../frontend/src/local/storageStore.js)):

- **Non-Extractable Runtime Key (`extractable: false`):** Active `dekKey` handles held in memory and session state are created via `importWorkspaceKeyBytes(rawBytes, false)` / `toNonExtractableKey()`, preventing `crypto.subtle.exportKey("raw", activeKey)` calls from extracting raw key material. Raw byte buffers used transiently during provisioning/re-wrapping are zeroed (`rawDek.fill(0)`) inside `finally` blocks.
- **No Raw Keys in `sessionStorage` or `localStorage`:** Both `sessionStorage["adpilot_session_dek_b64"]` and `localStorage["adpilot_session_dek_b64"]` are completely removed/absent (`expect(...).toBeNull()` verified).
- **Tab-Bound Session Vault for `F5` Refreshes:** Page refreshes remain seamless by pairing a random `32`-byte per-tab nonce in `sessionStorage["adpilot_session_vault_nonce"]` with a structured-cloned non-extractable `CryptoKey` + `sha256Hex(nonce)` in IndexedDB (`adpilot_session_vault_db`). Closing the tab/browser drops `sessionStorage`, which invalidates the nonce and triggers automatic deletion of the IndexedDB vault entry so the workspace locks and prompts for password unlock on reopen.
- **Logout & Account Switch Scrubbing:** Signing out (`logoutUser()`) or registering/signing into another account clears `activeDekKeyRef`, wipes `sessionStorage` nonces, deletes IndexedDB vault keys, clears `authStore`, and clears `corruptionWarnings`.

---

## 3. Registry & Account Lookup Privacy — **PASSED**

Previously, `registry.json` and `account.json` stored unsalted `sha256Hex(normalizedEmail)` digests.

- **Per-Folder Salted Lookup (`AdPilot/workspace.json`):** Each `AdPilot/` directory now maintains a unique random `32`-byte `lookup_salt` in `workspace.json`.
- **Stretched Lookup Digest (`lookup_version: 2`):** Account discovery uses `computeWorkspaceLookupDigest(email, lookup_salt)` powered by **PBKDF2-HMAC-SHA256 (`50,000` iterations)** over `"adpilot-lookup-v2:<normalized_email>"`. Neither `registry.json` nor new `account.json` files expose plaintext emails or bare unsalted SHA-256 digests.
- **Non-Destructive Backward-Compatible Auto-Migration:** Existing Stage 9C accounts carrying legacy `email_hash` continue authenticating seamlessly via fallback check in `findAccountRecordByEmail()`; upon successful login or recovery-key reset, `upgradeLegacyLookupDigest()` non-destructively upgrades their `account.json` and `registry.json` entry to `lookup_version: 2` (`lookup_digest`) and removes `email_hash`. Verified via automated test in [`securityHardening.spec.js`](../frontend/tests/securityHardening.spec.js).

---

## 4. External Data Transmission Audit — **PASSED**

Recursive static scan across every file in `frontend/src/` and the compiled `frontend/dist/` bundle verified:
- **Zero External HTTP Data Calls:** Recursive search of `frontend/src/` for `fetch(`, `XMLHttpRequest`, `sendBeacon`, `WebSocket`, `http://`, `https://`, `localhost:8000`, and `<a ` links found **zero** network API calls or outbound links (only the SVG namespace URI `xmlns="http://www.w3.org/2000/svg"` in `AdPilotLogo.vue:43`).
- **`frontend/src/api/client.js`:** Hardened guard (`LOCAL_FIRST_MODE = true`) throws if any code attempts to invoke `apiRequest()`.
- **All Domain Modules:** `auth.js`, `campaigns.js`, `analytics.js`, `optimizer.js`, `alerts.js`, `reports.js`, `settings.js`, `health.js`, and `backup.js` execute 100% client-side against local device storage.
- **Compiled Production Bundle (`frontend/dist/assets/*.js`):** String scan for `localhost:8000`, `/api/v1/auth`, `/api/v1/campaigns`, `/api/v1/analytics`, and `/api/v1/reports` returned **`0` matches**.
- **Unavoidable Static Hosting HTTP Metadata:** When served from a static CDN (Cloudflare Pages / GitHub Pages), standard HTTP asset request headers (`GET /index.html`, `/assets/*.js`, IP address, User-Agent, TLS handshake) are inherently visible to the static host while downloading the application shell; **zero** user passwords, account metadata, campaigns, budgets, analytics, reports, settings, or backups are ever sent.

---

## 5. Offline Application Support — **PASSED (App-Shell SW Automated) / NOT TESTED (Live Browser Offline Toggle)**

- **App-Shell-Only Service Worker Added ([`frontend/public/sw.js`](../frontend/public/sw.js), registered in [`main.js`](../frontend/src/main.js) only when `import.meta.env.PROD`):**
  - Pre-caches only core shell entries (`./`, `./index.html`, `./favicon.svg`) into versioned `adpilot-shell-v1`.
  - Network-first navigation with offline fallback to cached `./index.html`; cache-first static assets (`/assets/*`, `.svg`, scripts, styles, fonts).
  - **Strict Privacy Filter (`isCacheableStaticRequest`):** Explicitly refuses non-`GET`, cross-origin URLs, `/api/*`, `.adpilot.json`, `account.json`, `profile.json`, `settings.json`, `campaign.json`, `analytics.json`, `budget.json`, `alerts.json`, `registry.json`, and `workspace.json` so sensitive user files never enter HTTP `CacheStorage`.
  - **Non-Destructive Updates:** `activate` deletes only older `adpilot-shell-*` CacheStorage buckets and never touches IndexedDB, OPFS, FileSystem handles, or laptop folders.
- **Verification Status:**
  - Automated `vm` Service Worker unit tests in `securityHardening.spec.js`: **PASSED**.
  - Production copy verified at `frontend/dist/sw.js`: **PASSED**.
  - Live interactive Chrome/Edge offline reload after initial online load: **BLOCKED / NOT TESTED** (host Chrome `DevToolsActivePort` unavailable).

---

## 6. Honest Browser Security Limitations

1. **Same-Origin XSS Execution Boundary:** Making runtime `dekKey` handles `extractable: false` blocks reading raw AES bytes, and removing keys from Web Storage prevents trivial storage scraping. However, in any pure client-side browser application, malicious JavaScript executing via an XSS flaw on the same origin *while the workspace is actively unlocked* could still call `dekKey` via in-memory APIs or read DOM state. Mitigated by Vue template auto-escaping, zero third-party ad/analytics scripts, and recommended strict CSP headers on static hosting.
2. **Legacy Plaintext Backups Exported Prior to Stage 9E:** Previously exported Stage 9C `.adpilot.json` files stored on disk remain plaintext until deleted by the user (and still remain importable with an explicit warning badge so user data is never stranded).
3. **Physical/Local OS Malware:** File System Access API writes encrypted JSON blobs inside the user's chosen OS folder; OS-level malware/keyloggers on a compromised device could capture typed passwords or unlocked DOM content.
4. **Session Identity Hints in `localStorage`:** `adpilot_auth_user` (`full_name`, `email`, `account_id`) and a non-secret local session token remain in `localStorage` until Logout or account switch so the post-browser-restart Unlock screen knows which encrypted folder to offer unlocking; no password, password hash, lookup digest, or DEK is stored in `localStorage`.

---

## 7. Regression & Hardening Test Results (Executed After Final Code Edit)

1. **Frontend Vitest (`cd frontend; npm test`):** **PASSED** — **`10` test files, `36/36` tests passed**, zero warnings/EPERM errors, **`FE_TEST=0`**, including:
   - `tests/securityHardening.spec.js` (`5/5` passed — backup encryption/wrong password/tamper rejection/legacy import, non-extractable DEK & Web Storage check & account switching, salted `lookup_digest` + Stage 9C legacy migration, SettingsView encrypted export UI, `public/sw.js` app-shell offline & privacy filtering).
   - `tests/localFirst.spec.js` (`8/8` passed)
   - `tests/auth.spec.js` (`7/7` passed)
   - `tests/campaigns.spec.js` (`4/4` passed)
   - `tests/dashboard.spec.js` (`3/3` passed)
   - `tests/analytics.spec.js` (`3/3` passed)
   - `tests/alerts.spec.js` (`2/2` passed)
   - `tests/reports.spec.js` (`2/2` passed)
   - `tests/optimizer.spec.js` (`1/1` passed)
   - `tests/settings.spec.js` (`1/1` passed)
2. **Vite Production Build (`cd frontend; npm run build`):** **PASSED** — `1815` modules built cleanly in `3.65s` -> `dist/index.html`, `dist/sw.js`, `dist/favicon.svg`, `dist/assets/index-C_0haT-z.css` (`59.09 kB`), `dist/assets/index-BanBgOcJ.js` (`526.03 kB`), **`FE_BUILD=0`**.
3. **Backend Pytest Regression (`.\backend\.venv\Scripts\python.exe -m pytest backend\tests`):** **PASSED** — **`64 passed`** (`1` Starlette deprecation warning) in `8.35s`, **`BE_TEST=0`**.
4. **Live Chrome / Edge Manual Verification:** **BLOCKED** (host Chrome `DevToolsActivePort` not active).

---

## 8. Remaining Risks & Free Static Hosting Readiness

| Area | Status | Notes |
|---|---|---|
| Encrypted Backup & Integrity Checks | **PASSED** | PBKDF2-SHA256 (210k) + AES-256-GCM + SHA-256 inner digest |
| Active Key Protection & Session Scrubbing | **PASSED** | `extractable: false`, IndexedDB vault + `sessionStorage` nonce pairing |
| Account Lookup Salting & Migration | **PASSED** | Per-folder `workspace.json` salt + PBKDF2 (50k) + auto-upgrade of v1 accounts |
| External User-Data Transmission | **PASSED** | Zero network calls in source/tests/dist (`0` backend URLs) |
| App-Shell Service Worker (`sw.js`) | **PASSED** (Unit) / **NOT TESTED** (Live Browser) | Verify live offline refresh once in Chrome/Edge during manual pre-launch check |
| Automated Regressions & Build | **PASSED** | `36/36` Vitest (`0`), `64/64` Pytest (`0`), Vite build (`0`) |
| Live GUI Chrome/Edge Walkthrough | **BLOCKED** | Recommend 1 quick manual check with `npm run preview` before Stage 9F |

**Free Static Hosting Recommendation (Stage 9F):** **Cloudflare Pages (₹0/month)** serving `frontend/dist/` over HTTPS (mandatory for Web Crypto APIs, File System Access API, and Service Workers), with recommended security headers in `_headers` (configured in Stage 9F) such as `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and Content-Security-Policy blocking third-party scripts/connections (`connect-src 'self'`).

**STOPPED — Waiting for your approval to proceed to Stage 9F: Free Static Hosting Deployment (or re-run live Chrome DevTools QA once remote debugging is active).**

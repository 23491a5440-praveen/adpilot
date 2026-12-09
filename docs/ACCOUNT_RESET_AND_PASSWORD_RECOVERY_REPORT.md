# AdPilot – Account Reset & Password Recovery Verification Report

**Completed:** 2026-12-07  
**Scope:** Complete pre-reset database backup, account-data reset (preserving schema, Alembic history, and platform catalog), and secure SMTP-backed Password Recovery implementation.

---

## 1. Exact Database Backup Location

- **Active SQLite Database File:** `backend/data/adpilot_dev.db` (`155,648` bytes before backup)
- **Timestamped Backup File:** `backend/backups/adpilot_dev_backup_20261207_055116.db` (`155,648` bytes, gitignored via `backend/backups/`)

---

## 2. Backup Verification Result

- Created using SQLite's transactional `sqlite3.Connection.backup()` API before any deletions or migrations.
- Opened read-only (`mode=ro`) and verified:
  - `BACKUP_EXISTS: True` (`155,648` bytes)
  - `PRAGMA integrity_check`: **`ok`**
  - Pre-reset row counts confirmed in backup:
    - `users`: `2`
    - `campaigns`: `12`
    - `campaign_performance_metrics`: `110`
    - `campaign_alerts`: `11`
    - `budget_recommendations`: `9`
    - `revoked_tokens`: `4`
    - `advertising_platforms`: `3`
    - `alembic_version`: `1` (`95fded20c7c8`)

---

## 3. Exact Tables Cleared & Records Deleted

Executed inside a single transaction with `PRAGMA foreign_keys=ON` without dropping tables or deleting `adpilot_dev.db`:

| Table | Records Deleted | Post-Reset Count |
|---|---|---|
| `budget_recommendations` | `9` | `0` |
| `campaign_alerts` | `11` | `0` |
| `campaign_performance_metrics` | `110` | `0` |
| `campaigns` | `12` | `0` |
| `revoked_tokens` | `4` | `0` |
| `users` | `2` | `0` |
| `password_reset_tokens` *(added via `c4b8d19e2f01`)* | `0` | `0` |

- `backend/data/app_settings.json` did not exist on disk prior to reset (`SETTINGS_FILE_EXISTED_AND_CLEARED: False`).
- No new user account was seeded automatically; the workspace is ready for manual account registration.

---

## 4. Preserved Platform & Migration Records

- **Alembic History:** Preserved (`95fded20c7c8` upgraded cleanly to `c4b8d19e2f01 (head)` — `add_password_reset_and_token_version`).
- **Advertising Platform Catalog (`advertising_platforms` — 3 records preserved):**
  1. `id=1`, `code='google_ads'`, `name='Google Ads'`, `is_active=True`
  2. `id=2`, `code='instagram'`, `name='Instagram'`, `is_active=True`
  3. `id=3`, `code='youtube'`, `name='YouTube'`, `is_active=True`

---

## 5. Password Recovery Implementation Details

### Backend (`backend/`)
- **ORM & Migration ([password_reset_token.py](../backend/app/models/password_reset_token.py), [user.py](../backend/app/models/user.py), [c4b8d19e2f01](../backend/alembic/versions/c4b8d19e2f01_add_password_reset_and_token_version.py))**:
  - Added `password_reset_tokens` (`user_id` FK `ON DELETE CASCADE`, unique `token_hash` storing SHA-256 hex digest, `expires_at`, `used_at`, `created_at`).
  - Added `users.token_version` (`DEFAULT 1`), incremented atomically on every password reset so all existing active JWTs across all sessions fail immediately (`401`).
- **Endpoints ([auth.py](../backend/app/routers/auth.py), [auth_service.py](../backend/app/services/auth_service.py), [security.py](../backend/app/core/security.py))**:
  - `POST /api/v1/auth/forgot-password`: Applies sliding-window rate limiting (`429 Too Many Requests`), checks SMTP/dev-mode availability before querying user existence (`503` if unconfigured), generates `secrets.token_urlsafe(32)`, invalidates prior unused tokens, stores SHA-256 hash (`15`-minute expiry), sends email via stdlib `smtplib`, and returns an identical generic `200` message for known and unknown emails.
  - `POST /api/v1/auth/reset-password`: Validates token hash, expiry, single-use `used_at`, and password strength (8–128 chars, letters + numbers), hashes new password with **Argon2id**, marks tokens used, and increments `users.token_version`.

### Frontend (`frontend/`)
- Added **`Forgot Password?`** link on [LoginView.vue](../frontend/src/views/LoginView.vue) -> `/forgot-password`.
- Created [ForgotPasswordView.vue](../frontend/src/views/ForgotPasswordView.vue) (`/forgot-password`) and [ResetPasswordView.vue](../frontend/src/views/ResetPasswordView.vue) (`/reset-password?token=...`) matching the minimal `#F3F4F6` / `#FFFFFF` / `#172554` / `#2563EB` design system, with loading/error/success states, password rules validation, and show/hide password toggles.

---

## 6. SMTP Configuration Requirements

Configured via `.env` (documented in [.env.example](../.env.example), no hardcoded credentials, zero paid APIs):

| Variable | Purpose | Default |
|---|---|---|
| `SMTP_HOST` | SMTP server hostname (required for email sending) | `""` |
| `SMTP_PORT` | SMTP port (`587` STARTTLS, `465` SSL) | `587` |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | Optional SMTP auth credentials (stored only in `.env`) | `""` |
| `SMTP_FROM_EMAIL` | Sender address (`From` header, required) | `""` |
| `SMTP_USE_TLS` / `SMTP_USE_SSL` | Transport security flags | `true` / `false` |
| `FRONTEND_BASE_URL` | Base URL used to build `/reset-password?token=...` | `http://localhost:5173` |
| `PASSWORD_RESET_EXPIRE_MINUTES` | Token lifetime in minutes | `15` |
| `PASSWORD_RESET_RATE_LIMIT_MAX` / `WINDOW_SECONDS` | Sliding-window rate limit per IP & email | `5` / `900` |
| `DEV_RETURN_RESET_LINK` | Non-production local dev opt-in only; forcibly disabled when `APP_ENV=production` | `false` |

When `SMTP_HOST` or `SMTP_FROM_EMAIL` is unconfigured (and dev override is disabled), `/api/v1/auth/forgot-password` fails closed with HTTP `503` instructing the administrator to configure SMTP rather than pretending an email was sent or leaking tokens.

---

## 7. Backend Test Results

Command: `cd backend; .\.venv\Scripts\pytest.exe -v`
- **Result:** **64 passed, 1 warning in 20.86s** (all 9 test modules passed, including 5 new password-recovery tests in [test_password_recovery.py](../backend/tests/test_password_recovery.py) covering known/unknown email equivalence, SHA-256 token storage, single-use/expired/superseded/invalid tokens, old-vs-new login, multi-session revocation, rate limiting, mocked `smtplib` failures, unconfigured `503`, and production token guard).

---

## 8. Frontend Test Results

Command: `cd frontend; npm test`
- **Result:** **8 test files passed, 27 tests passed in 48.83s** (including Forgot Password link + [ForgotPasswordView.vue](../frontend/src/views/ForgotPasswordView.vue) + [ResetPasswordView.vue](../frontend/src/views/ResetPasswordView.vue) test coverage in [auth.spec.js](../frontend/tests/auth.spec.js)).

---

## 9. Production Build Result

Command: `cd frontend; npm run build`
- **Result:** **Passed** (`vite v6.4.6`, `1806 modules transformed`, emitted `dist/index.html` `0.56 kB`, `dist/assets/index-C1n-gl4b.css` `53.30 kB`, `dist/assets/index-4kZCoLs0.js` `424.57 kB`, built in `35.78s`).

---

## 10. Limitations & Remaining Manual Steps

1. **Real SMTP Email Delivery Not Live-Tested:** SMTP transport (`smtplib.SMTP` / `SMTP_SSL`) was unit-tested using a fake SMTP transport (`tests/test_password_recovery.py`) because no live SMTP server credentials are configured in `.env`. Before using email password recovery live, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` in `.env` (or explicitly set `DEV_RETURN_RESET_LINK=true` strictly during local development when `APP_ENV=development`).
2. **In-Memory Rate Limiter Scope:** Password-reset rate limiting stores timestamps per backend worker process (`auth_service._RESET_RATE_BUCKETS`). Multi-worker production deployments would benefit from a shared store (e.g., Redis or DB table).
3. **Manual Account Registration:** All prior accounts were cleared cleanly; register a fresh account via `http://localhost:5173/register` when starting the app.

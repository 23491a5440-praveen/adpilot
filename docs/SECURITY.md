# AdPilot Security Audit & Controls

This document records the Stage 7 security audit of the AdPilot codebase and configuration.

---

## 1. Authentication & Cryptography

- **Password Hashing (`backend/app/core/security.py`)**:
  - Uses `pwdlib.PasswordHash.recommended()` (**Argon2id**).
  - Plain-text passwords are never persisted, logged, or serialized (`UserResponse` excludes `hashed_password`).
- **JWT Signing & Validation (`backend/app/core/security.py`)**:
  - Issues HS256 JWTs containing `sub` (`user_id`), `email`, unique UUID4 `jti`, `iat`, and `exp`.
  - Default expiration is `ACCESS_TOKEN_EXPIRE_MINUTES=60`.
  - Rejects missing `Bearer` headers, invalid signatures, missing claims (`jti`/`sub`), expired tokens, and inactive accounts (`401 Unauthorized`).
- **Logout Token Revocation (`auth_service.logout_token`, `revoked_tokens`)**:
  - Calling `POST /api/v1/auth/logout` persists the token's `jti` and expiration in `revoked_tokens`.
  - Every protected dependency checks `auth_repository.is_token_revoked(db, str(jti))` before admitting the request.
- **Password Recovery Security (`password_reset_tokens`, `users.token_version`, `email_service.py`)**:
  - Generates `32`-byte cryptographically random URL-safe tokens (`secrets.token_urlsafe(32)`) and persists only their **SHA-256** hex digests (`token_hash`) with a short `15`-minute expiration (`PASSWORD_RESET_EXPIRE_MINUTES`).
  - Tokens are single-use (`used_at` timestamp), prior unused tokens are invalidated when a new reset is requested, and sliding-window rate limiting (`429 Too Many Requests`) protects `POST /api/v1/auth/forgot-password`.
  - Returning identical generic responses prevents account enumeration; missing SMTP configuration fails closed with HTTP `503` without pretending an email was sent; `DEV_RETURN_RESET_LINK` is forcibly disabled whenever `APP_ENV=production`.
  - Completing a password reset increments `users.token_version`, immediately invalidating all existing JWT sessions across all devices.

---

## 2. Secret Keys & Environment Handling

- **Environment Loading (`backend/app/core/config.py`)**:
  - Secrets (`AUTH_SECRET_KEY`, `MSSQL_PASSWORD`, `DATABASE_URL`) are loaded from `.env` via `pydantic-settings` and never hardcoded in source code.
  - When `APP_ENV.lower() == "production"`, `effective_auth_secret` raises `RuntimeError` if `AUTH_SECRET_KEY` is blank.
  - In `development`/`test` modes, an ephemeral `secrets.token_urlsafe(48)` key is generated per process only if `AUTH_SECRET_KEY` is omitted.
- **Git Protection (`.gitignore`)**:
  - Ignores `.env`, `.env.*` (preserving `.env.example` and `frontend/.env.example`), `backend/data/`, and SQLite files (`*.db`, `*.sqlite`, `*.sqlite3`, `*.db-journal`, `*.db-wal`, `*.db-shm`)—added during Stage 7 audit.

---

## 3. Authorization & User Data Isolation

- **Protected APIs**: All business endpoints (`/campaigns`, `/analytics/*`, `/optimizer/*`, `/alerts/*`, `/reports/*`, `/settings`, `/platforms`) depend on `get_current_user`.
- **Ownership Scoping**: All campaign, metric, alert, optimizer, and report queries filter explicitly on `Campaign.user_id == current_user.id`. Accessing another user's campaign or alert ID returns `404 Not Found` rather than leaking existence.
- **Settings Isolation**: `settings_service.py` keys records under `users["user_<id>"]` inside `backend/data/app_settings.json`.
- **Known Scope Limitation**: `advertising_platforms` is a shared reference table without per-user `is_active` rows; platform count aggregations remain scoped per `current_user.id`.

---

## 4. SQL Injection, CORS, Error Handling & Logging

- **SQL Injection Prevention**:
  - All repository queries use SQLAlchemy 2.0 ORM expressions and bound query parameters (`ilike`, `==`, `:email`, `:uid`).
  - `ensure_database_exists()` validates `MSSQL_DATABASE` strictly against `^[A-Za-z0-9_]+$` and excludes `master` before creating a database.
- **CORS (`backend/app/main.py`)**:
  - Restricted to origins listed in `BACKEND_CORS_ORIGINS` (defaults to `http://localhost:5173,http://127.0.0.1:5173`).
  - Stage 6 added `expose_headers=["Content-Disposition"]` so cross-origin CSV downloads preserve backend-supplied filenames safely without exposing arbitrary headers.
- **Error Sanitization & Logs**:
  - Database errors (`SQLAlchemyError`) return a generic `503 Service Unavailable` payload; unexpected errors return generic `500` without stack traces.
  - `check_database_connection()` omits raw credentials/passwords from messages; `check_connection.py` strips any `user:pass@` portion via `.split('@')[-1]`.
  - No application code logs JWTs, passwords, or `.env` secrets.

---

## 5. Production Security Checklist

Before deploying AdPilot outside local development:
1. Set `APP_ENV=production`.
2. Generate a unique `AUTH_SECRET_KEY` (`>= 32` random bytes, never reuse the `.env.example` placeholder).
3. Restrict `BACKEND_CORS_ORIGINS` strictly to your HTTPS frontend origin(s) (never `*`).
4. Terminate TLS (HTTPS) in front of both the SPA and FastAPI ASGI server.
5. Use dedicated least-privilege database credentials (or Windows Auth on internal Windows networks) and back up the database regularly.
6. Periodically schedule cleanup of expired rows in `revoked_tokens` (via `auth_repository.cleanup_expired_tokens` or maintenance script).

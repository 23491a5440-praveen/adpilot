# AdPilot API Documentation

Base prefix: `/api/v1` (configured by `API_V1_PREFIX`). Interactive OpenAPI documentation is available at `/docs` when the backend server is running.

All private endpoints require `Authorization: Bearer <access_token>`. Standard JSON error responses return HTTP `401`, `404`, `409`, `422`, `500`, or `503` with `{ "detail": "..." }`.

---

## 1. Health & Service Info

### `GET /` (Public)
Returns service metadata (`service`, `message`, `health_endpoint`, `docs_url`).

### `GET /api/v1/health` (Public)
Checks database connectivity via `SELECT 1`.
- **200 Response**:
  ```json
  {
    "service": "AdPilot API",
    "version": "0.1.0",
    "environment": "development",
    "api_status": "running",
    "database_status": "connected",
    "database_detail": "Connected via configured DATABASE_URL (sqlite).",
    "timestamp": "2026-12-03T04:00:00+00:00"
  }
  ```
  `database_status` is `"connected"` or `"unavailable"`.

---

## 2. Authentication (`/api/v1/auth`)

### `POST /api/v1/auth/register` (Public)
- **Body**: `{ "full_name": "Alex Rivera", "email": "alex@company.com", "password": "Password123" }`
  - `full_name`: 2–120 chars; `password`: 8–128 chars containing letters and digits.
- **201 Response**: `{ "access_token", "token_type": "bearer", "expires_in", "user": { "id", "full_name", "email", "is_active", "created_at" } }`
- **Errors**: `409 Conflict` if email exists; `422` on validation failure.

### `POST /api/v1/auth/login` (Public)
- **Body**: `{ "email": "alex@company.com", "password": "Password123" }`
- **200 Response**: `AuthTokenResponse` (same schema as `/register`).
- **Errors**: `401 Unauthorized` on invalid credentials or inactive user.

### `POST /api/v1/auth/logout` (Protected)
Revokes the active token's `jti` inside `revoked_tokens`.
- **200 Response**: `{ "message": "Logged out successfully." }`

### `GET /api/v1/auth/me` (Protected)
- **200 Response**: `UserResponse` (`id`, `full_name`, `email`, `is_active`, `created_at`). Never returns `hashed_password`.

### `POST /api/v1/auth/forgot-password` (Public)
Initiates single-use email password recovery (`15`-minute expiry, sliding-window rate limited).
- **Body**: `{ "email": "alex@company.com" }`
- **200 Response**: `{ "message": "If an account with that email address exists, a password reset link has been sent.", "dev_reset_url": null }`
  *(Response never reveals whether an account exists and never exposes tokens in production. Returns HTTP `503` if SMTP is not configured, and `429` when rate limit is exceeded.)*

### `POST /api/v1/auth/reset-password` (Public)
Consumes a single-use recovery token, updates the password (Argon2id), and increments `users.token_version` to revoke all active JWT sessions.
- **Body**: `{ "token": "<raw-reset-token>", "new_password": "NewPassword123" }`
- **200 Response**: `{ "message": "Your password has been reset successfully. Please sign in with your new password." }`
- **Errors**: `400 Bad Request` on invalid, expired, superseded, or reused tokens; `422` on weak password validation.

---

## 3. Campaign Management (`/api/v1/campaigns`) — Owner-Scoped

### `POST /api/v1/campaigns` (`201 Created`)
- **Body**:
  - `name` (1–150 non-whitespace chars)
  - `platform_id` (`int > 0`, must reference an active platform)
  - `objective`: `"awareness" | "traffic" | "conversions"`
  - `status`: `"draft" | "active" | "paused" | "completed"`
  - `total_budget` (`Decimal > 0`), `daily_budget` (`Decimal > 0`, `<= total_budget`)
  - `start_date` (`YYYY-MM-DD`), `end_date` (`>= start_date`)
- **201 Response**: `CampaignResponse` (includes nested `platform: { id, code, name, is_active }`).

### `GET /api/v1/campaigns` (`200 OK`)
- **Query Params**: `page` (`>= 1`), `page_size` (`1–100`), `platform_id`, `platform` (`google_ads`, `instagram`, `youtube`, or name), `status`, `search`.
- **200 Response**: `{ "items": [CampaignResponse], "pagination": { "total", "page", "page_size", "total_pages", "has_next", "has_prev" } }`.

### `GET /api/v1/campaigns/{campaign_id}` (`200 OK`)
Returns a single owned campaign or `404 Not Found`.

### `PUT /api/v1/campaigns/{campaign_id}` (`200 OK`)
Partial or full update (`CampaignUpdate`, requires at least one field; re-validates cross-field budget & date rules after merge).

### `DELETE /api/v1/campaigns/{campaign_id}` (`204 No Content`)
Deletes an owned campaign and cascades metrics, alerts, and recommendations.

---

## 4. Advertising Analytics (`/api/v1/analytics`) — Owner-Scoped

Common optional query parameters across analytics endpoints: `start_date`, `end_date`, `platform_id`, `platform`, `campaign_id` (`campaign_ids` array on `/campaign-comparison`).

### `GET /api/v1/analytics/overview`
Returns aggregated `total_campaigns`, `active_campaigns`, `total_budget`, `total_spend`, `remaining_budget`, `budget_utilization_pct`, `total_impressions`, `total_clicks`, `total_conversions`, `ctr_pct`, `cpc`, `cpa`, `conversion_rate_pct`, `revenue`, `roas`, `roas_available`, `roas_note`, `includes_simulated_data`, `data_source_note`, `date_range`.

### `GET /api/v1/analytics/campaign-performance`
Returns chronological `series` of daily `DailyPerformancePoint` rows plus period totals.

### `GET /api/v1/analytics/campaign-comparison`
Returns per-campaign metrics array (`campaigns: [CampaignComparisonItem]`).

### `GET /api/v1/analytics/budget-summary`
Returns overall budget totals, `by_platform`, `by_status`, and `overspending_campaigns` (`>= 85%` utilization).

---

## 5. Smart Budget Optimizer (`/api/v1/optimizer`) — Read-Only, Owner-Scoped

Query params: `start_date`, `end_date`, `platform_id`, `platform`, and `campaign_id` (on `/recommendations`).

### `GET /api/v1/optimizer/recommendations`
Returns:
- `recommendations`: array of `OptimizerRecommendationItem` (`performance_score`, `category`, `action`, `current_budget`, `suggested_budget`, `budget_difference`, `current_allocation_pct`, `expected_allocation_pct`, `explanation`, metric ratios, `has_sufficient_data`, `includes_simulated_data`).
- `allocation_summary`: aggregate totals including `within_total_budget_cap` and `safety_notice`.

### `GET /api/v1/optimizer/allocation-summary`
Returns `OptimizerAllocationSummary`.

### `GET /api/v1/optimizer/recommendations/{campaign_id}`
Returns `OptimizerRecommendationItem` for a single owned campaign (`404` if not owned/found).

---

## 6. Smart Alerts (`/api/v1/alerts`) — Owner-Scoped

### `GET /api/v1/alerts`
- **Query Params**: `severity` (`info | warning | critical`), `campaign_id`, `is_read` (`bool`), `evaluate` (`bool`, default `true` — idempotent evaluation).
- **200 Response**: `{ "alerts": [AlertItem], "total", "unread_count", "includes_simulated_data", "data_source_note" }`.

### `POST /api/v1/alerts/evaluate`
Runs all 7 alert detection rules against owned campaigns without creating duplicates. Returns `{ "created_count", "total_alerts", "alerts" }`.

### `PATCH /api/v1/alerts/{alert_id}/read`
- **Body**: `{ "is_read": true }` (defaults to `true`).
- **200 Response**: Updated `AlertItem` (`404` if not owned/found).

---

## 7. Reports & CSV Exports (`/api/v1/reports`) — Owner-Scoped

Common query params: `start_date`, `end_date`, `platform_id`, `platform`, `campaign_id`.

### `GET /api/v1/reports/summary`
Returns `campaign_reports`, `platform_reports`, and `spending_report` (`by_platform`, `by_campaign`, `daily_trend`).

### `GET /api/v1/reports/export/campaigns.csv`
### `GET /api/v1/reports/export/platforms.csv`
### `GET /api/v1/reports/export/spending.csv`
Returns `text/csv; charset=utf-8` with `Content-Disposition: attachment; filename="..."` (exposed via CORS `Access-Control-Expose-Headers`).

---

## 8. Settings & Platforms (`/api/v1/settings`, `/api/v1/platforms`)

### `GET /api/v1/settings`
Returns per-user `preferences`, `thresholds`, `persistence_mode`, `persistence_note`, and `updated_at`.

### `PUT /api/v1/settings`
Validates and persists per-user settings (`preferences.currency`: `INR | USD | EUR | GBP`; `date_format`: `YYYY-MM-DD | DD/MM/YYYY | MM/DD/YYYY`; `default_date_range`: `all | last_7_days | last_30_days`; and `thresholds` requiring `budget_warning_pct < budget_critical_pct`).

### `GET /api/v1/platforms`
Returns configured platforms with per-user `campaign_count`.

### `PATCH /api/v1/platforms/{platform_id}`
- **Body**: `{ "is_active": true | false }`
- Updates platform availability safely without deleting referenced platforms.

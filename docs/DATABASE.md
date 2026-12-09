# AdPilot Database Guide

This document describes the SQLAlchemy ORM schema, constraints, Alembic migrations, local SQLite development setup, and intended Microsoft SQL Server configuration.

---

## 1. Schema Overview & Relationships

```text
users (id, email [unique], hashed_password, is_active)
  |  1 -> N (fk_campaigns_user_id, ON DELETE CASCADE)
  v
campaigns (id, user_id, platform_id, name, status, objective,
           total_budget, daily_budget, start_date, end_date)
  ^  N <- 1 (platform_id -> advertising_platforms.id, ON DELETE NO ACTION)
  |
  +--- 1 -> N (ON DELETE CASCADE) ---> campaign_performance_metrics
  +--- 1 -> N (ON DELETE CASCADE) ---> budget_recommendations
  +--- 1 -> N (ON DELETE CASCADE) ---> campaign_alerts

advertising_platforms (id, code [unique], name [unique], is_active)
revoked_tokens (id, jti [unique], expires_at, revoked_at)
```

---

## 2. Table Definitions

### `users`
| Column | Type | Constraints |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `full_name` | `String(120)` | Not null |
| `email` | `String(255)` | Unique, indexed, not null |
| `hashed_password` | `String(255)` | Not null (Argon2id hash) |
| `is_active` | `Boolean` | Not null, default `True` |
| `token_version` | `Integer` | Not null, default `1` (incremented on password reset to revoke active JWTs) |
| `created_at` | `DateTime` | Not null, UTC timestamp |
| `updated_at` | `DateTime` | Not null, UTC timestamp |

### `password_reset_tokens`
| Column | Type | Constraints |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `user_id` | `Integer` | FK -> `users.id` (`ON DELETE CASCADE`), indexed |
| `token_hash` | `String(64)` | Unique, indexed, not null (SHA-256 hex digest) |
| `expires_at` | `DateTime` | Indexed, not null |
| `used_at` | `DateTime` | Nullable (set on consumption/invalidation) |
| `created_at` | `DateTime` | Not null, UTC timestamp |

### `revoked_tokens`
| Column | Type | Constraints |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `jti` | `String(64)` | Unique, indexed, not null |
| `expires_at` | `DateTime` | Indexed, not null |
| `revoked_at` | `DateTime` | Not null |

### `advertising_platforms`
| Column | Type | Constraints |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `code` | `String(50)` | Unique, indexed, not null (`google_ads`, `instagram`, `youtube`) |
| `name` | `String(100)` | Unique, not null |
| `description` | `String(255)` | Nullable |
| `is_active` | `Boolean` | Not null, default `True` |
| `created_at` | `DateTime` | Not null |

### `campaigns`
| Column | Type | Constraints & Checks |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `user_id` | `Integer` | FK -> `users.id` (`ON DELETE CASCADE`), indexed |
| `platform_id` | `Integer` | FK -> `advertising_platforms.id` (`ON DELETE NO ACTION`), indexed |
| `name` | `String(150)` | Indexed, not null |
| `status` | `String(30)` | Check: `('draft', 'active', 'paused', 'completed')` |
| `objective` | `String(50)` | Check: `('awareness', 'traffic', 'conversions')` |
| `total_budget` | `Numeric(12, 2)` | Check: `total_budget > 0` |
| `daily_budget` | `Numeric(12, 2)` | Check: `daily_budget > 0` and `daily_budget <= total_budget` |
| `start_date` | `Date` | Not null |
| `end_date` | `Date` | Check: `end_date >= start_date` |
| `created_at` / `updated_at` | `DateTime` | Not null |

Composite indexes: `ix_campaigns_platform_status`, `ix_campaigns_user_status`.

### `campaign_performance_metrics`
| Column | Type | Constraints & Checks |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `campaign_id` | `Integer` | FK -> `campaigns.id` (`ON DELETE CASCADE`), indexed |
| `recorded_date` | `Date` | Indexed, unique together with `campaign_id` (`uq_campaign_metrics_campaign_date`) |
| `impressions` | `Integer` | Check: `>= 0` |
| `clicks` | `Integer` | Check: `>= 0` and `clicks <= impressions` |
| `spend` | `Numeric(12, 2)` | Check: `>= 0` |
| `conversions` | `Integer` | Check: `>= 0` |
| `simulated_revenue` | `Numeric(12, 2)` | Check: `>= 0` |
| `is_simulated` | `Boolean` | Not null, default `True` |
| `created_at` | `DateTime` | Not null |

### `budget_recommendations`
| Column | Type | Constraints & Checks |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `campaign_id` | `Integer` | FK -> `campaigns.id` (`ON DELETE CASCADE`) |
| `current_budget` | `Numeric(12, 2)` | Check: `> 0` |
| `recommended_budget` | `Numeric(12, 2)` | Check: `>= 0` |
| `recommendation_reason` | `String(500)` | Not null |
| `rule_code` | `String(50)` | Not null |
| `status` | `String(20)` | Check: `('pending', 'applied', 'dismissed')` |
| `created_at` | `DateTime` | Not null |

### `campaign_alerts`
| Column | Type | Constraints & Checks |
|---|---|---|
| `id` | `Integer` | Primary key, autoincrement |
| `campaign_id` | `Integer` | FK -> `campaigns.id` (`ON DELETE CASCADE`) |
| `alert_type` | `String(50)` | Indexed, not null |
| `alert_message` | `String(500)` | Not null |
| `severity` | `String(20)` | Check: `('info', 'warning', 'critical')` |
| `is_read` | `Boolean` | Indexed, default `False` |
| `created_at` | `DateTime` | Not null |

---

## 3. Alembic Migrations

Three sequential revisions live in `backend/alembic/versions/`:

1. **`204c82568a19_initial_adpilot_schema.py`**: Creates `advertising_platforms`, `campaigns`, `budget_recommendations`, `campaign_alerts`, and `campaign_performance_metrics`.
2. **`95fded20c7c8_add_users_auth_and_campaign_ownership.py`**: Creates `users` and `revoked_tokens`, backfills `campaigns.user_id` safely if legacy unowned rows exist (creating `demo@adpilot.local` with a random Argon2id password if needed), and enforces `NOT NULL` + foreign key `fk_campaigns_user_id` using Alembic `batch_alter_table` for both SQLite and SQL Server compatibility.
3. **`c4b8d19e2f01_add_password_reset_and_token_version.py`**: Adds `users.token_version` (`DEFAULT 1`) and creates the `password_reset_tokens` table with `fk_password_reset_user_id` (`ON DELETE CASCADE`).

Run migrations from `backend/`:

```powershell
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\alembic.exe upgrade head
```

---

## 4. SQLite Local Development vs. Microsoft SQL Server Configuration

### Current Local Development Setup (SQLite)
When `DATABASE_URL` is configured (for example `DATABASE_URL=sqlite:///./data/adpilot_dev.db`):
- `Settings.build_mssql_url()` resolves relative `sqlite:///./...` paths against `backend/` so `alembic` and `uvicorn` always point to the same database file.
- `get_engine()` configures `check_same_thread=False` and runs `PRAGMA foreign_keys=ON` on every SQLite connection so cascade deletes and foreign key checks enforce cleanly.
- All automated Pytest tests and local E2E restart verification were executed against SQLite.

### Intended Production Configuration (Microsoft SQL Server)
When `DATABASE_URL` is **unset**, `Settings.build_mssql_url()` constructs a `mssql+pyodbc://` URL using:
- `MSSQL_HOST` (e.g., `localhost\SQLEXPRESS` — omits `:port` for named instances)
- `MSSQL_PORT` (optional integer port when not using a named instance)
- `MSSQL_DATABASE` (e.g., `AdPilotDB`)
- `MSSQL_AUTH_MODE` (`windows` -> `Trusted_Connection=yes`, or `sql` -> URL-encoded `MSSQL_USER` / `MSSQL_PASSWORD`)
- `MSSQL_DRIVER` (recommended: `ODBC Driver 18 for SQL Server`)
- `MSSQL_TRUST_SERVER_CERTIFICATE` (`yes` for self-signed local certificates)

> **Honest Verification Status:** SQL Server URL building, password URL-encoding, driver options, and offline T-SQL DDL (`alembic upgrade head --sql`) are covered by `tests/test_windows_sql_config.py` and `tests/test_health.py`. A **live Microsoft SQL Server instance has not been executed or tested** on this development machine.

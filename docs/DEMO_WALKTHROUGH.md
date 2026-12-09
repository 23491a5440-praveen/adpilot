# AdPilot Demo Walkthrough & 5-Minute Presentation Script

Use this guide to demonstrate **AdPilot – AI-Powered Advertising Campaign Management & Budget Optimizer** smoothly in a live portfolio review, academic evaluation, or technical interview on Windows.

---

## 1. Before You Start (Local Setup Verification)

Open two **Windows PowerShell 5.1** terminals in the project directory:

**Terminal 1 — FastAPI Backend (`backend/`):**
```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Vue 3 Frontend (`frontend/`):**
```powershell
npm run dev
```

*(Optional)* If you want a pre-populated demo account in addition to a fresh empty-workspace account, run `.\.venv\Scripts\python.exe -m app.db.seed` inside `backend/` (note the generated runtime password printed once to stdout for `demo@adpilot.local`).

---

## 2. Step-by-Step Demo Walkthrough (5-Minute Script)

### Minute 0:00 – 0:45 | Introduction, Brand Identity & Authentication
- Open `http://localhost:5173/login`.
- Point out the minimal light SaaS interface (`#F3F4F6`, `#FFFFFF`, `#172554`, `#2563EB`) and the custom geometric **A** SVG logo & matching browser tab `favicon.svg`.
- Switch to **Create Account** (`/register`) and register a new user (e.g., `Alex Rivera`), highlighting client + Pydantic password validation, **Argon2id** password hashing, and **HS256 JWT** session creation.

### Minute 0:45 – 1:45 | Empty Workspace & Separated Demo Campaign (`DEMO DATA`)
- Upon entering the Dashboard (`/`), explain the strict data separation rule:
  - Top card honestly states **`Actual Campaigns: 0 — No real campaigns yet`**.
  - Below it sits **`Summer Product Promotion – Demo`** (`Google Ads`, `Demo / Sample`, badged **`DEMO DATA`**) with simulated example KPIs (`₹50,000` budget, `₹32,000` spent, `120,000` impressions, `4,800` clicks, `240` conversions, `4%` CTR, `₹6.67` CPC, `5%` Conversion Rate, `3.2x` ROAS) and 4 interactive Chart.js graphs (*Impressions Over Time*, *Clicks Over Time*, *Conversions Over Time*, *Budget Spent vs. Remaining Budget*).
  - Emphasize that demo data lives read-only on the frontend and is **never saved into SQLite/SQL Server or mixed with real user data**.

### Minute 1:45 – 2:45 | Campaign Management CRUD (`/campaigns`)
- Click **Campaigns** in the navy sidebar.
- Click **+ New Campaign**, create `"Q4 Search Launch"` (`Google Ads`, `Active`, `$5,000` total budget, `$250` daily budget), and show real-time table persistence.
- Demonstrate **Edit** (update budget), **Search & Platform/Status Filter**, and cross-field validation (`daily_budget > total_budget` rejected cleanly).

### Minute 2:45 – 3:45 | Analytics, Alerts & Read-Only Budget Optimizer
- Switch to **Overview** (`/`) or **Analytics** (`/analytics`) to show real campaign data replacing the empty-state demo preview automatically.
- *(If demonstrating the seeded portfolio account `demo@adpilot.local`, walk through the populated metrics charts, `Approaching Budget Limit >= 85%` cards, and Top-Performing Campaigns table.)*
- Open **Budget Optimizer** (`/optimizer`) and select a campaign: explain the transparent `0–100` performance score breakdown, `within_total_budget_cap` safety guarantee, and advisory-only design (**never alters campaign budgets automatically**).
- Open **Alerts** (`/alerts`): click **Evaluate Rules** to demonstrate idempotent rule evaluation across 7 conditions and mark an alert as read.

### Minute 3:45 – 4:45 | Reports, CSV Export & Settings
- Open **Reports** (`/reports`), review Campaign, Platform, and Daily Spending breakdowns, and click **Export Campaigns CSV** to download an RFC-4180 CSV file via authenticated CORS request.
- Open **Settings** (`/settings`): show display currency/date preference persistence, alert threshold validation (`Budget Warning < Budget Critical`), platform status toggles, and live `/api/v1/health` API/DB status.

### Minute 4:45 – 5:00 | Security & Sign-Out Wrap-Up
- Click **Sign out** in the top bar: explain server-side JWT `jti` revocation (`revoked_tokens`), automatic redirect to `/login`, and route protection (`401` / `/login?redirect=...`) for protected URLs.

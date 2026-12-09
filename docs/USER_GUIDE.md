# AdPilot User Guide

Welcome to **AdPilot**, your workspace for managing advertising campaigns across Google Ads, Instagram, and YouTube, monitoring efficiency metrics, and reviewing budget reallocation recommendations.

---

## 1. Register an Account

1. Open `http://localhost:5173/register` (or click **Create Account** on the Sign In screen).
2. Enter your **Name** (at least 2 characters), **Email**, **Password** (at least 8 characters including letters and numbers), and **Confirm password**.
3. Click **Create Account**. Your private workspace is created immediately and you are redirected to the Dashboard.

---

## 2. Log In, Recover Password, and Log Out

- **Log In**: Visit `http://localhost:5173/login`, enter your **Email address** and **Password** (click the eye icon to show/hide your password), and click **Sign In**.
- **Forgot Password**: Click **Forgot Password?** on the Sign In page (`/forgot-password`), enter your account email, and click **Send Reset Link** (requires SMTP configured by the administrator). Open the emailed link (`/reset-password?token=...`), enter and confirm a strong new password (8+ characters with letters and numbers), and click **Reset Password**. Existing active sessions are signed out automatically.
- **Log Out**: Click **Sign out** in the top navigation bar at any time. AdPilot revokes your JWT session token on the backend and clears your local browser session.

---

## 3. Navigate the Dashboard (`Overview`)

Use the left navy sidebar (or the top-left menu button on smaller screens) to switch between sections:
- **Overview** (`/`): Portfolio KPIs, efficiency ratios, daily clicks & conversions trend, platform budget chart, top-performing campaigns, and ≥ 85% budget alerts.
- **Campaigns** (`/campaigns`): Create, edit, filter, search, and delete campaigns.
- **Analytics** (`/analytics`): Detailed date/platform filtering, comparison tables, and metric ratios.
- **Budget Optimizer** (`/optimizer`): Rule-based `0–100` campaign scoring and budget adjustment suggestions.
- **Reports** (`/reports`): Structured campaign, platform, and spending reports with CSV downloads.
- **Alerts** (`/alerts`): Overspend, high-CPA, low-CTR, and pacing risk notifications.
- **Settings** (`/settings`): Display preferences, alert thresholds, platform toggles, and backend connection status.

Use the top search bar on desktop to jump straight to `/campaigns` pre-filtered by campaign name.

---

## 4. Create, Update, Search, Filter, and Delete Campaigns

Open **Campaigns** from the sidebar:
- **Create**: Click **+ New Campaign**, enter Campaign Name, Platform (`Google Ads`, `Instagram`, or `YouTube`), Objective (`Conversions`, `Traffic`, or `Awareness`), Status (`Draft`, `Active`, `Paused`, or `Completed`), Total Budget, Daily Budget (`<= Total Budget`), Start Date, and End Date (`>= Start Date`), then click **Create Campaign**.
- **Search & Filter**: Type in the search box or filter by Platform and Status; use page controls for paginated results.
- **Edit**: Click **Edit** on any campaign row, adjust fields, and click **Save Changes**.
- **Delete**: Click **Delete** on a campaign row and confirm removal. Deleting a campaign removes its associated metrics, recommendations, and alerts.

---

## 5. View Analytics

Open **Analytics** from the sidebar:
1. Optionally select **Start Date**, **End Date**, or **Platform**, then click **Apply Filters**.
2. Inspect calculated **CTR**, **CPC**, **CPA**, **Conversion Rate**, **Budget Utilization**, and **ROAS** (displayed as `Unavailable` whenever revenue or spend is zero/missing).
3. Review the **Daily Performance** line chart, **Platform Budget Comparison** bar chart, and **Campaign Comparison** table.

---

## 6. View Budget Optimization Recommendations

Open **Budget Optimizer** from the sidebar:
1. Review the top allocation summary cards (**Total Current Budget**, **Total Suggested Budget**, **Reallocation Pool**, and **Budget Cap Status**).
2. Inspect each campaign's **Performance Score (0–100)**, **Action** (`Increase Budget`, `Reduce Budget`, `Maintain Budget`, or `Insufficient Data`), and explanation bullets.
3. Select a campaign in the inspector panel to inspect its score factor breakdown.

> **Important Safety Rule:** Recommendations are advisory only. AdPilot never modifies your campaign budgets automatically—if you agree with a suggestion, update the campaign manually on the **Campaigns** page.

---

## 7. Evaluate and Read Alerts

Open **Alerts** from the sidebar:
- Filter alerts by **Severity** (`Critical`, `Warning`, `Info`), **Campaign**, or **Read State**.
- Click **Evaluate Rules** to re-scan your campaigns against your saved Settings thresholds without creating duplicate alerts.
- Click **Mark as Read** / **Mark Unread** on any alert card to manage triage.

---

## 8. Generate and Export Campaign Reports

Open **Reports** from the sidebar:
1. Filter by **Start Date**, **End Date**, **Platform**, or a specific **Campaign** and click **Apply Filters**.
2. Switch or review **Campaign Performance**, **Platform Performance**, and **Spending Breakdown** tables & charts.
3. Click **Export Campaigns CSV**, **Export Platforms CSV**, or **Export Spending CSV** to download RFC-4180 CSV reports for spreadsheets.

---

## 9. Change Application Settings

Open **Settings** from the sidebar:
- **Display Preferences**: Choose currency display (`INR`, `USD`, `EUR`, `GBP`—formats displayed numbers without FX conversion), date format (`YYYY-MM-DD`, `DD/MM/YYYY`, `MM/DD/YYYY`), default date range, and notification toggles.
- **Alert Thresholds**: Configure Budget Warning %, Budget Critical % (`Warning < Critical`), Low CTR %, High CPA, and High Spend thresholds, then click **Save Settings**.
- **Advertising Platforms & Health**: View live API/database connection status or enable/disable available platforms.

---

## 10. Understanding Demo / Sample Campaign Data

- **When your workspace has no real campaigns yet (`0` records):** The Dashboard displays an explicit empty-state notice (`Actual Campaigns: 0 — No real campaigns yet`) alongside a clearly labelled **`DEMO DATA`** preview (`Summer Product Promotion – Demo`, Google Ads, `₹50,000` budget, `₹32,000` spent, `120,000` impressions, `4,800` clicks, `240` conversions, `4%` CTR, `₹6.67` CPC, `5%` CVR, `3.2x` ROAS) and 4 sample charts.
- These demo figures are static illustrations stored in the frontend only—they are **never** written into your database.
- **Once you create or seed real campaigns:** The Dashboard switches exclusively to your live backend analytics without showing or mixing the static `DEMO DATA` card.
- If your workspace uses seeded metrics from `app.db.seed`, a banner notes that recorded metrics carry `is_simulated = true` (simulated ad metrics, not live platform integrations).

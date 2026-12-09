/**
 * Clearly labeled simulated demo datasets for illustrating AdPilot UI previews
 * when a workspace has no real campaigns yet.
 * Never written to the backend database or mixed into real campaign analytics.
 */

export const DEMO_SAMPLE_CAMPAIGN = {
  isDemo: true,
  demoBadge: "DEMO DATA",
  campaignName: "Summer Product Promotion – Demo",
  platform: "Google Ads",
  status: "Demo / Sample",
  currency: "INR",
  metrics: {
    totalBudget: 50000,
    amountSpent: 32000,
    remainingBudget: 18000,
    utilizationPct: 64,
    impressions: 120000,
    clicks: 4800,
    conversions: 240,
    ctrPct: 4,
    cpc: 6.67,
    conversionRatePct: 5,
    roas: 3.2,
  },
  timeSeries: {
    labels: ["Day 1", "Day 2", "Day 3", "Day 4", "Day 5", "Day 6", "Day 7"],
    impressions: [14000, 15500, 16800, 17200, 18500, 19200, 18800],
    clicks: [560, 620, 672, 688, 740, 768, 752],
    conversions: [28, 31, 34, 34, 37, 38, 38],
  },
};

export const DEMO_OVERVIEW_KPIS = {
  totalCampaigns: 12,
  totalBudget: 32700,
  totalSpend: 17320,
  totalClicks: 41890,
  totalConversions: 1642,
};

export const DEMO_PERFORMANCE_SERIES = {
  labels: ["Nov 26", "Nov 27", "Nov 28", "Nov 29", "Nov 30", "Dec 01", "Dec 02"],
  clicks: [5420, 5810, 5690, 6140, 6320, 6080, 6430],
  conversions: [204, 226, 218, 241, 256, 242, 255],
  spend: [2280, 2410, 2350, 2540, 2610, 2510, 2620],
};

export const DEMO_BUDGET_UTILIZATION = [
  { name: "Google Ads", allocated: 12000, spent: 7370 },
  { name: "Instagram", allocated: 10700, spent: 5590 },
  { name: "YouTube", allocated: 10000, spent: 4360 },
];

export const DEMO_STATUS_BREAKDOWN = [
  { status: "active", label: "Active", count: 6, share: 50 },
  { status: "paused", label: "Paused", count: 2, share: 17 },
  { status: "completed", label: "Completed", count: 2, share: 17 },
  { status: "draft", label: "Draft", count: 2, share: 16 },
];

export const DEMO_RECENT_CAMPAIGNS = [
  {
    id: 1,
    name: "Q4 Search - High Intent SaaS Leads",
    platform: "Google Ads",
    status: "active",
    totalBudget: 5000,
    spent: 2350,
    clicks: 2790,
    conversions: 209,
  },
];

export const DEMO_OPTIMIZER_PREVIEWS = [];
export const DEMO_ALERTS_PREVIEW = [];

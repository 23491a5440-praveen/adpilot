/**
 * Pure JavaScript local analytics, budget optimization, alert evaluation, and
 * RFC-4180 CSV reporting engine mirroring AdPilot backend formulas.
 */

export const SAFETY_NOTICE =
  "Recommendations only based on available recorded metrics. " +
  "AdPilot never modifies campaign budgets automatically, and results are not guaranteed.";

const DEFAULT_PLATFORMS = [
  {
    id: 1,
    code: "google_ads",
    name: "Google Ads",
    description: "Search and Shopping campaign simulation.",
    is_active: true,
  },
  {
    id: 2,
    code: "instagram",
    name: "Instagram",
    description: "Social feed, Stories, and Reels campaign simulation.",
    is_active: true,
  },
  {
    id: 3,
    code: "youtube",
    name: "YouTube",
    description: "In-stream and Shorts video campaign simulation.",
    is_active: true,
  },
];

export const DEFAULT_PREFERENCES = {
  currency: "INR",
  date_format: "YYYY-MM-DD",
  default_date_range: "all",
  notifications_enabled: true,
  email_digest_enabled: false,
};

export const DEFAULT_THRESHOLDS = {
  budget_warning_pct: "85.00",
  budget_critical_pct: "100.00",
  low_ctr_threshold: "1.00",
  high_cpa_threshold: "55.00",
  high_spend_threshold: "200.00",
};

export const ALERT_TITLES = {
  budget_exhausted: "Budget Exhausted (100%+)",
  overspend: "Budget Approaching Limit (85%+)",
  high_spend_low_conversions: "High Spend with Low Conversions",
  low_ctr: "Low Click-Through Rate (CTR)",
  high_cpa: "High Cost Per Acquisition (CPA)",
  ending_soon: "Campaign Approaching End Date",
  no_performance_data: "No Recorded Performance Data",
};

export function getDefaultPlatforms() {
  return DEFAULT_PLATFORMS.map((p) => ({ ...p }));
}

function round2(num) {
  return Math.round((Number(num || 0) + Number.EPSILON) * 100) / 100;
}

function fmt2(num) {
  return round2(num).toFixed(2);
}

function validateDateRange(startDate, endDate) {
  if (startDate && endDate && endDate < startDate) {
    throw new Error("end_date must not be earlier than start_date.");
  }
  return {
    start_date: startDate || null,
    end_date: endDate || null,
  };
}

function buildDataSourceNote(hasRows, includesSimulated, context = "metrics") {
  if (!hasRows) {
    return "No performance metric records matched the selected filters.";
  }
  if (includesSimulated) {
    if (context === "optimizer") {
      return "Recommendations computed using simulated advertising metrics (is_simulated=true).";
    }
    if (context === "reports") {
      return "Report figures include simulated advertising data (is_simulated=true).";
    }
    if (context === "alerts") {
      return "Alerts are evaluated from simulated advertising performance metrics (is_simulated=true).";
    }
    return "Metrics include simulated advertising performance data (is_simulated=true).";
  }
  return context === "reports"
    ? "Report figures calculated from recorded campaign performance data."
    : context === "optimizer"
      ? "Recommendations computed using recorded campaign performance metrics."
      : "Metrics calculated from recorded campaign performance data.";
}

export function calculateCtr(clicks, impressions) {
  if (!impressions || impressions <= 0 || !clicks || clicks <= 0) return 0;
  return round2((clicks / impressions) * 100);
}

export function calculateCpc(spend, clicks) {
  if (!clicks || clicks <= 0) return null;
  return round2(spend / clicks);
}

export function calculateCpa(spend, conversions) {
  if (!conversions || conversions <= 0) return null;
  return round2(spend / conversions);
}

export function calculateConversionRate(conversions, clicks) {
  if (!clicks || clicks <= 0 || !conversions || conversions <= 0) return 0;
  return round2((conversions / clicks) * 100);
}

export function calculateBudgetUtilization(spend, totalBudget) {
  if (!totalBudget || totalBudget <= 0 || !spend || spend <= 0) return 0;
  return round2((spend / totalBudget) * 100);
}

export function calculateRoas(revenue, spend) {
  if (revenue === null || revenue === undefined || Number(revenue) <= 0) {
    return {
      roas: null,
      roas_available: false,
      roas_note: "Revenue data is unavailable or zero; ROAS cannot be calculated.",
    };
  }
  if (Number(spend) <= 0) {
    return {
      roas: null,
      roas_available: false,
      roas_note: "Total spend is zero; ROAS cannot be calculated.",
    };
  }
  return {
    roas: round2(Number(revenue) / Number(spend)),
    roas_available: true,
    roas_note: null,
  };
}

export function computeMetricTotals({
  impressions = 0,
  clicks = 0,
  conversions = 0,
  spend = 0,
  revenue = null,
}) {
  const cleanSpend = round2(spend);
  const cleanRevenue = revenue !== null && revenue !== undefined ? round2(revenue) : 0;
  const roasRes = calculateRoas(revenue, cleanSpend);
  const cpc = calculateCpc(cleanSpend, clicks);
  const cpa = calculateCpa(cleanSpend, conversions);

  return {
    impressions: Number(impressions || 0),
    clicks: Number(clicks || 0),
    conversions: Number(conversions || 0),
    spend: fmt2(cleanSpend),
    revenue: fmt2(cleanRevenue),
    ctr_pct: fmt2(calculateCtr(clicks, impressions)),
    cpc: cpc === null ? null : fmt2(cpc),
    cpa: cpa === null ? null : fmt2(cpa),
    conversion_rate_pct: fmt2(calculateConversionRate(conversions, clicks)),
    roas: roasRes.roas === null ? null : fmt2(roasRes.roas),
    roas_available: roasRes.roas_available,
    roas_note: roasRes.roas_note,
  };
}

/**
 * Aggregate metrics across local campaign bundles according to date/platform/campaign filters.
 */
function aggregateCampaignBundles(bundles, filters = {}) {
  const { startDate = "", endDate = "", platform = "", platformId = null, campaignId = null, campaignIds = null } = filters;

  const filtered = bundles.filter((b) => {
    const c = b.campaign;
    if (!c) return false;
    if (platformId && Number(c.platform_id) !== Number(platformId)) return false;
    if (platform && c.platform?.code !== platform) return false;
    if (campaignId && Number(c.id) !== Number(campaignId)) return false;
    if (Array.isArray(campaignIds) && campaignIds.length > 0 && !campaignIds.includes(Number(c.id))) {
      return false;
    }
    return true;
  });

  return filtered.map((b) => {
    const c = b.campaign;
    const metrics = (b.metrics || []).filter((m) => {
      if (startDate && m.recorded_date < startDate) return false;
      if (endDate && m.recorded_date > endDate) return false;
      return true;
    });

    let impressions = 0;
    let clicks = 0;
    let conversions = 0;
    let spend = 0;
    let revenue = 0;
    let hasSimulated = false;

    for (const m of metrics) {
      impressions += Number(m.impressions || 0);
      clicks += Number(m.clicks || 0);
      conversions += Number(m.conversions || 0);
      spend += Number(m.spend || 0);
      revenue += Number(m.revenue || 0);
      if (m.is_simulated) hasSimulated = true;
    }

    return {
      campaign_id: Number(c.id),
      campaign_folder: c.campaign_folder,
      campaign_name: c.name,
      platform_id: Number(c.platform_id),
      platform_code: c.platform?.code || "google_ads",
      platform_name: c.platform?.name || "Google Ads",
      status: c.status,
      objective: c.objective,
      total_budget: Number(c.total_budget || 0),
      daily_budget: Number(c.daily_budget || 0),
      start_date: c.start_date,
      end_date: c.end_date,
      impressions,
      clicks,
      conversions,
      spend: round2(spend),
      revenue: round2(revenue),
      metric_rows: metrics.length,
      has_simulated: hasSimulated,
      filtered_metrics: metrics,
    };
  });
}

export function computeAnalyticsOverview(bundles, filters = {}) {
  const date_range = validateDateRange(filters.startDate, filters.endDate);
  const rows = aggregateCampaignBundles(bundles, filters);

  const total_campaigns = rows.length;
  const active_campaigns = rows.filter((r) => r.status === "active").length;
  const total_budget = round2(rows.reduce((sum, r) => sum + r.total_budget, 0));

  const impressions = rows.reduce((sum, r) => sum + r.impressions, 0);
  const clicks = rows.reduce((sum, r) => sum + r.clicks, 0);
  const conversions = rows.reduce((sum, r) => sum + r.conversions, 0);
  const spend = rows.reduce((sum, r) => sum + r.spend, 0);
  const revenue = rows.reduce((sum, r) => sum + r.revenue, 0);
  const hasMetricRows = rows.some((r) => r.metric_rows > 0);
  const includesSimulated = rows.some((r) => r.has_simulated);

  const totals = computeMetricTotals({
    impressions,
    clicks,
    conversions,
    spend,
    revenue: hasMetricRows ? revenue : null,
  });
  const remaining_budget = fmt2(total_budget - Number(totals.spend));
  const budget_utilization_pct = fmt2(
    calculateBudgetUtilization(Number(totals.spend), total_budget)
  );

  return {
    total_campaigns,
    active_campaigns,
    total_budget: fmt2(total_budget),
    total_spend: totals.spend,
    remaining_budget,
    budget_utilization_pct,
    total_impressions: totals.impressions,
    total_clicks: totals.clicks,
    total_conversions: totals.conversions,
    ctr_pct: totals.ctr_pct,
    cpc: totals.cpc,
    cpa: totals.cpa,
    conversion_rate_pct: totals.conversion_rate_pct,
    revenue: totals.revenue,
    roas: totals.roas,
    roas_available: totals.roas_available,
    roas_note: totals.roas_note,
    includes_simulated_data: includesSimulated,
    data_source_note: buildDataSourceNote(hasMetricRows, includesSimulated),
    date_range,
  };
}

export function computeCampaignPerformance(bundles, filters = {}) {
  const date_range = validateDateRange(filters.startDate, filters.endDate);
  const rows = aggregateCampaignBundles(bundles, filters);

  const byDate = new Map();
  for (const r of rows) {
    for (const m of r.filtered_metrics) {
      const key = m.recorded_date;
      if (!byDate.has(key)) {
        byDate.set(key, {
          recorded_date: key,
          impressions: 0,
          clicks: 0,
          conversions: 0,
          spend: 0,
          revenue: 0,
          has_simulated: false,
        });
      }
      const bucket = byDate.get(key);
      bucket.impressions += Number(m.impressions || 0);
      bucket.clicks += Number(m.clicks || 0);
      bucket.conversions += Number(m.conversions || 0);
      bucket.spend += Number(m.spend || 0);
      bucket.revenue += Number(m.revenue || 0);
      if (m.is_simulated) bucket.has_simulated = true;
    }
  }

  const dailyList = Array.from(byDate.values()).sort((a, b) =>
    a.recorded_date.localeCompare(b.recorded_date)
  );

  const series = dailyList.map((d) => {
    const dt = computeMetricTotals({
      impressions: d.impressions,
      clicks: d.clicks,
      conversions: d.conversions,
      spend: d.spend,
      revenue: d.revenue,
    });
    return {
      recorded_date: d.recorded_date,
      impressions: dt.impressions,
      clicks: dt.clicks,
      spend: dt.spend,
      conversions: dt.conversions,
      revenue: dt.revenue,
      ctr_pct: dt.ctr_pct,
      cpc: dt.cpc,
      cpa: dt.cpa,
      conversion_rate_pct: dt.conversion_rate_pct,
      roas: dt.roas,
      roas_available: dt.roas_available,
      includes_simulated_data: d.has_simulated,
    };
  });

  const hasRows = series.length > 0;
  const includesSimulated = series.some((s) => s.includes_simulated_data);
  const totals = computeMetricTotals({
    impressions: series.reduce((sum, s) => sum + s.impressions, 0),
    clicks: series.reduce((sum, s) => sum + s.clicks, 0),
    conversions: series.reduce((sum, s) => sum + s.conversions, 0),
    spend: series.reduce((sum, s) => sum + Number(s.spend), 0),
    revenue: hasRows ? series.reduce((sum, s) => sum + Number(s.revenue), 0) : null,
  });

  return {
    series,
    total_impressions: totals.impressions,
    total_clicks: totals.clicks,
    total_conversions: totals.conversions,
    total_spend: totals.spend,
    revenue: totals.revenue,
    ctr_pct: totals.ctr_pct,
    cpc: totals.cpc,
    cpa: totals.cpa,
    conversion_rate_pct: totals.conversion_rate_pct,
    roas: totals.roas,
    roas_available: totals.roas_available,
    roas_note: totals.roas_note,
    includes_simulated_data: includesSimulated,
    data_source_note: buildDataSourceNote(hasRows, includesSimulated),
    date_range,
  };
}

export function computeCampaignComparison(bundles, filters = {}) {
  const date_range = validateDateRange(filters.startDate, filters.endDate);
  const rows = aggregateCampaignBundles(bundles, filters);

  let hasMetricRows = false;
  let includesSimulated = false;

  const items = rows.map((r) => {
    const rowHasMetrics = r.metric_rows > 0;
    hasMetricRows = hasMetricRows || rowHasMetrics;
    includesSimulated = includesSimulated || r.has_simulated;

    const totals = computeMetricTotals({
      impressions: r.impressions,
      clicks: r.clicks,
      conversions: r.conversions,
      spend: r.spend,
      revenue: rowHasMetrics ? r.revenue : null,
    });
    const remainingBudget = fmt2(r.total_budget - Number(totals.spend));
    const utilizationPct = fmt2(calculateBudgetUtilization(Number(totals.spend), r.total_budget));

    return {
      campaign_id: r.campaign_id,
      campaign_name: r.campaign_name,
      platform_id: r.platform_id,
      platform_code: r.platform_code,
      platform_name: r.platform_name,
      status: r.status,
      objective: r.objective,
      total_budget: fmt2(r.total_budget),
      daily_budget: fmt2(r.daily_budget),
      spend: totals.spend,
      remaining_budget: remainingBudget,
      budget_utilization_pct: utilizationPct,
      impressions: totals.impressions,
      clicks: totals.clicks,
      conversions: totals.conversions,
      ctr_pct: totals.ctr_pct,
      cpc: totals.cpc,
      cpa: totals.cpa,
      conversion_rate_pct: totals.conversion_rate_pct,
      revenue: totals.revenue,
      roas: totals.roas,
      roas_available: totals.roas_available,
      roas_note: totals.roas_note,
      includes_simulated_data: r.has_simulated,
    };
  });

  items.sort((a, b) => {
    const diff = Number(b.spend) - Number(a.spend);
    return diff !== 0 ? diff : a.campaign_id - b.campaign_id;
  });

  return {
    campaigns: items,
    includes_simulated_data: includesSimulated,
    data_source_note: buildDataSourceNote(hasMetricRows, includesSimulated),
    date_range,
  };
}

export function computeBudgetSummary(bundles, filters = {}) {
  const date_range = validateDateRange(filters.startDate, filters.endDate);
  const rows = aggregateCampaignBundles(bundles, filters);

  let totalBudget = 0;
  let totalSpend = 0;
  let hasMetricRows = false;
  let includesSimulated = false;

  const platformBuckets = new Map();
  const statusCounts = new Map();
  const overspending = [];

  for (const r of rows) {
    hasMetricRows = hasMetricRows || r.metric_rows > 0;
    includesSimulated = includesSimulated || r.has_simulated;

    totalBudget += r.total_budget;
    totalSpend += r.spend;

    statusCounts.set(r.status, (statusCounts.get(r.status) || 0) + 1);

    if (!platformBuckets.has(r.platform_id)) {
      platformBuckets.set(r.platform_id, {
        platform_id: r.platform_id,
        platform_code: r.platform_code,
        platform_name: r.platform_name,
        campaign_count: 0,
        active_campaign_count: 0,
        total_budget: 0,
        total_spend: 0,
      });
    }
    const bucket = platformBuckets.get(r.platform_id);
    bucket.campaign_count += 1;
    if (r.status === "active") bucket.active_campaign_count += 1;
    bucket.total_budget += r.total_budget;
    bucket.total_spend += r.spend;

    const util = calculateBudgetUtilization(r.spend, r.total_budget);
    if (util >= 85) {
      overspending.push({
        campaign_id: r.campaign_id,
        campaign_name: r.campaign_name,
        platform_name: r.platform_name,
        total_budget: fmt2(r.total_budget),
        total_spend: fmt2(r.spend),
        budget_utilization_pct: fmt2(util),
      });
    }
  }

  const by_platform = Array.from(platformBuckets.values())
    .sort((a, b) => a.platform_name.localeCompare(b.platform_name))
    .map((b) => ({
      platform_id: b.platform_id,
      platform_code: b.platform_code,
      platform_name: b.platform_name,
      campaign_count: b.campaign_count,
      active_campaign_count: b.active_campaign_count,
      total_budget: fmt2(b.total_budget),
      total_spend: fmt2(b.total_spend),
      remaining_budget: fmt2(b.total_budget - b.total_spend),
      budget_utilization_pct: fmt2(calculateBudgetUtilization(b.total_spend, b.total_budget)),
    }));

  const by_status = Array.from(statusCounts.entries())
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([status, count]) => ({
      status,
      count,
      share_pct: rows.length > 0 ? fmt2((count / rows.length) * 100) : "0.00",
    }));

  overspending.sort(
    (a, b) => Number(b.budget_utilization_pct) - Number(a.budget_utilization_pct)
  );

  return {
    total_campaigns: rows.length,
    total_budget: fmt2(totalBudget),
    total_spend: fmt2(totalSpend),
    remaining_budget: fmt2(totalBudget - totalSpend),
    budget_utilization_pct: fmt2(calculateBudgetUtilization(totalSpend, totalBudget)),
    by_platform,
    by_status,
    overspending_campaigns: overspending,
    includes_simulated_data: includesSimulated,
    data_source_note: buildDataSourceNote(hasMetricRows, includesSimulated),
    date_range,
  };
}

export function calculatePerformanceScore({
  ctr_pct,
  conversion_rate_pct,
  cpc,
  cpa,
  conversions,
  spend,
  roas,
  roas_available,
  utilization_pct,
  remaining_budget,
  status,
}) {
  const reasons = [];
  const ctrNum = Number(ctr_pct);
  const convRateNum = Number(conversion_rate_pct);
  const spendNum = Number(spend);
  const cpaNum = cpa === null ? null : Number(cpa);
  const cpcNum = cpc === null ? null : Number(cpc);
  const roasNum = roas === null ? null : Number(roas);
  const utilNum = Number(utilization_pct);
  const remNum = Number(remaining_budget);

  let ctrPts = 4;
  if (ctrNum >= 3.0) ctrPts = 25;
  else if (ctrNum >= 1.5) ctrPts = 18;
  else if (ctrNum >= 0.8) ctrPts = 10;
  reasons.push(`CTR ${ctrNum.toFixed(2)}% (${ctrPts}/25 pts)`);

  let convPts = 2;
  if (convRateNum >= 5.0) convPts = 20;
  else if (convRateNum >= 2.5) convPts = 14;
  else if (convRateNum >= 1.0) convPts = 8;

  let cpaPts = 5;
  if (conversions > 0 && cpaNum !== null) {
    if (cpaNum <= 25.0) cpaPts = 15;
    else if (cpaNum <= 55.0) cpaPts = 10;
    else cpaPts = 3;
    reasons.push(
      `Conv. rate ${convRateNum.toFixed(2)}% & CPA $${cpaNum.toFixed(2)} (${convPts + cpaPts}/35 pts)`
    );
  } else if (spendNum > 0) {
    cpaPts = 0;
    reasons.push(`0 conversions on $${spendNum.toFixed(2)} spend (${convPts}/35 pts)`);
  } else {
    reasons.push(`No spend recorded (${convPts + cpaPts}/35 pts)`);
  }

  let returnPts = 8;
  if (roas_available && roasNum !== null) {
    if (roasNum >= 3.0) returnPts = 25;
    else if (roasNum >= 2.0) returnPts = 18;
    else if (roasNum >= 1.2) returnPts = 10;
    else returnPts = 3;
    reasons.push(`ROAS ${roasNum.toFixed(2)}x (${returnPts}/25 pts)`);
  } else if (cpcNum !== null) {
    if (cpcNum <= 1.2) returnPts = 18;
    else if (cpcNum <= 2.5) returnPts = 12;
    else returnPts = 5;
    reasons.push(`ROAS unavailable; CPC $${cpcNum.toFixed(2)} (${returnPts}/25 pts)`);
  } else {
    reasons.push("ROAS & CPC unavailable (8/25 pts)");
  }

  let pacingPts = 2;
  if (status === "active" && utilNum < 85.0 && remNum > 0) {
    pacingPts = 15;
  } else if (utilNum < 100.0 && remNum > 0) {
    pacingPts = 8;
  }
  reasons.push(`Budget utilization ${utilNum.toFixed(1)}% (${pacingPts}/15 pts)`);

  return {
    score: ctrPts + convPts + cpaPts + returnPts + pacingPts,
    reasons,
  };
}

export function computeOptimizerPlan(bundles, filters = {}) {
  const date_range = validateDateRange(filters.startDate, filters.endDate);
  const rows = aggregateCampaignBundles(bundles, {
    startDate: filters.startDate,
    endDate: filters.endDate,
    platform: filters.platform,
    platformId: filters.platformId,
  });

  const totalCurrentBudget = round2(rows.reduce((sum, r) => sum + r.total_budget, 0));
  const hasMetricRows = rows.some((r) => r.metric_rows > 0);
  const includesSimulated = rows.some((r) => r.has_simulated);

  const drafts = [];
  let freedPool = 0;
  let totalDesiredIncrease = 0;

  for (const row of rows) {
    const currentBudget = round2(row.total_budget);
    const totals = computeMetricTotals({
      impressions: row.impressions,
      clicks: row.clicks,
      conversions: row.conversions,
      spend: row.spend,
      revenue: row.metric_rows > 0 ? row.revenue : null,
    });
    const remainingBudget = round2(currentBudget - Number(totals.spend));
    const utilizationPct = calculateBudgetUtilization(Number(totals.spend), currentBudget);
    const hasSufficientData = row.metric_rows > 0 && totals.impressions > 0;

    if (!hasSufficientData) {
      drafts.push({
        row,
        totals,
        currentBudget,
        remainingBudget,
        utilizationPct,
        hasSufficientData: false,
        score: null,
        category: "insufficient_data",
        action: "insufficient_data",
        suggestedBudget: currentBudget,
        desiredIncrease: 0,
        explanation:
          "Insufficient recorded performance data in the selected window; keeping current budget unchanged.",
      });
      continue;
    }

    const { score, reasons } = calculatePerformanceScore({
      ctr_pct: totals.ctr_pct,
      conversion_rate_pct: totals.conversion_rate_pct,
      cpc: totals.cpc,
      cpa: totals.cpa,
      conversions: totals.conversions,
      spend: totals.spend,
      roas: totals.roas,
      roas_available: totals.roas_available,
      utilization_pct: utilizationPct,
      remaining_budget: remainingBudget,
      status: row.status,
    });
    const scoreSummary = `Performance score ${score}/100 (${reasons.join("; ")}).`;

    if (row.status === "completed" || row.status === "draft") {
      drafts.push({
        row,
        totals,
        currentBudget,
        remainingBudget,
        utilizationPct,
        hasSufficientData: true,
        score,
        category: "inactive",
        action: "maintain",
        suggestedBudget: currentBudget,
        desiredIncrease: 0,
        explanation: `Campaign status is '${row.status}', so no budget reallocation is proposed. ${scoreSummary}`,
      });
      continue;
    }

    if (
      utilizationPct >= 90 &&
      (score < 60 || (totals.roas_available && Number(totals.roas) < 1.5))
    ) {
      const reduction = round2(currentBudget * 0.2);
      const suggestedBudget = round2(currentBudget - reduction);
      freedPool = round2(freedPool + reduction);
      drafts.push({
        row,
        totals,
        currentBudget,
        remainingBudget,
        utilizationPct,
        hasSufficientData: true,
        score,
        category: "spending_too_quickly",
        action: "decrease",
        suggestedBudget,
        desiredIncrease: 0,
        explanation: `Spending quickly (${utilizationPct.toFixed(1)}% budget utilized) without strong return. Recommend trimming by 20% ($${reduction.toFixed(2)}) to reallocate toward higher-scoring campaigns. ${scoreSummary}`,
      });
    } else if (score < 45) {
      const reduction = round2(currentBudget * 0.25);
      const suggestedBudget = round2(currentBudget - reduction);
      freedPool = round2(freedPool + reduction);
      drafts.push({
        row,
        totals,
        currentBudget,
        remainingBudget,
        utilizationPct,
        hasSufficientData: true,
        score,
        category: "poor_performance",
        action: "decrease",
        suggestedBudget,
        desiredIncrease: 0,
        explanation: `Underperforming relative to efficiency benchmarks; recommend reducing budget by 25% ($${reduction.toFixed(2)}). ${scoreSummary}`,
      });
    } else if (row.status === "active" && score >= 70 && remainingBudget > 0) {
      const desiredInc = round2(currentBudget * 0.2);
      totalDesiredIncrease = round2(totalDesiredIncrease + desiredInc);
      drafts.push({
        row,
        totals,
        currentBudget,
        remainingBudget,
        utilizationPct,
        hasSufficientData: true,
        score,
        category: "strong_performer",
        action: "increase",
        suggestedBudget: currentBudget,
        desiredIncrease: desiredInc,
        factorSummary: scoreSummary,
        explanation: "",
      });
    } else {
      drafts.push({
        row,
        totals,
        currentBudget,
        remainingBudget,
        utilizationPct,
        hasSufficientData: true,
        score,
        category: "steady",
        action: "maintain",
        suggestedBudget: currentBudget,
        desiredIncrease: 0,
        explanation: `Balanced performance; maintain current budget allocation. ${scoreSummary}`,
      });
    }
  }

  if (totalDesiredIncrease > 0) {
    const scale = Math.min(1, freedPool / totalDesiredIncrease);
    let remainingPool = freedPool;
    for (const d of drafts) {
      if (d.category !== "strong_performer") continue;
      if (freedPool <= 0) {
        d.action = "maintain";
        d.suggestedBudget = d.currentBudget;
        d.explanation = `Strong performer, but no excess budget is available from underperforming campaigns without exceeding the overall budget cap. ${d.factorSummary}`;
      } else {
        const rawGrant = Math.floor((d.desiredIncrease * scale + 1e-9) * 100) / 100;
        const grant = Math.min(rawGrant, remainingPool);
        remainingPool = round2(remainingPool - grant);
        if (grant > 0) {
          d.suggestedBudget = round2(d.currentBudget + grant);
          d.explanation = `Strong performer eligible for +$${grant.toFixed(2)} reallocated from underperforming/overspending campaigns (within total budget cap). ${d.factorSummary}`;
        } else {
          d.action = "maintain";
          d.suggestedBudget = d.currentBudget;
          d.explanation = `Strong performer, but available reallocation pool was exhausted. ${d.factorSummary}`;
        }
      }
    }
  }

  let totalSuggestedBudget = 0;
  let incCount = 0;
  let decCount = 0;
  let maintCount = 0;
  let insuffCount = 0;

  let recommendations = drafts.map((d) => {
    const row = d.row;
    const totals = d.totals;
    totalSuggestedBudget = round2(totalSuggestedBudget + d.suggestedBudget);
    const diff = round2(d.suggestedBudget - d.currentBudget);
    const currentAlloc =
      totalCurrentBudget > 0 ? fmt2((d.currentBudget / totalCurrentBudget) * 100) : "0.00";
    const expectedAlloc =
      totalCurrentBudget > 0 ? fmt2((d.suggestedBudget / totalCurrentBudget) * 100) : "0.00";

    if (d.action === "increase") incCount += 1;
    else if (d.action === "decrease") decCount += 1;
    else if (d.action === "insufficient_data") insuffCount += 1;
    else maintCount += 1;

    return {
      campaign_id: row.campaign_id,
      campaign_name: row.campaign_name,
      platform_id: row.platform_id,
      platform_code: row.platform_code,
      platform_name: row.platform_name,
      campaign_status: row.status,
      performance_score: d.score,
      category: d.category,
      action: d.action,
      current_budget: fmt2(d.currentBudget),
      suggested_budget: fmt2(d.suggestedBudget),
      budget_difference: fmt2(diff),
      current_allocation_pct: currentAlloc,
      expected_allocation_pct: expectedAlloc,
      explanation: d.explanation,
      ctr_pct: totals.ctr_pct,
      cpc: totals.cpc,
      cpa: totals.cpa,
      conversion_rate_pct: totals.conversion_rate_pct,
      roas: totals.roas,
      roas_available: totals.roas_available,
      budget_utilization_pct: fmt2(d.utilizationPct),
      remaining_budget: fmt2(d.remainingBudget),
      has_sufficient_data: d.hasSufficientData,
      includes_simulated_data: row.has_simulated,
    };
  });

  recommendations.sort((a, b) => {
    const scoreA = a.performance_score ?? -1;
    const scoreB = b.performance_score ?? -1;
    if (scoreB !== scoreA) return scoreB - scoreA;
    return a.campaign_id - b.campaign_id;
  });

  const allocation_summary = {
    total_campaigns: recommendations.length,
    total_current_budget: fmt2(totalCurrentBudget),
    total_suggested_budget: fmt2(totalSuggestedBudget),
    net_budget_difference: fmt2(totalSuggestedBudget - totalCurrentBudget),
    reallocation_pool: fmt2(freedPool),
    within_total_budget_cap: totalSuggestedBudget <= totalCurrentBudget,
    campaigns_to_increase: incCount,
    campaigns_to_decrease: decCount,
    campaigns_to_maintain: maintCount,
    campaigns_insufficient_data: insuffCount,
    includes_simulated_data: includesSimulated,
    data_source_note: buildDataSourceNote(hasMetricRows, includesSimulated, "optimizer"),
    safety_notice: SAFETY_NOTICE,
    date_range,
  };

  if (filters.campaignId) {
    recommendations = recommendations.filter(
      (r) => Number(r.campaign_id) === Number(filters.campaignId)
    );
  }

  return { recommendations, allocation_summary };
}

/**
 * Evaluate all 7 alert rules for a single campaign bundle and merge without duplicates.
 */
export function evaluateAlertsForBundle(bundle, thresholds = DEFAULT_THRESHOLDS, referenceDate = null) {
  const c = bundle.campaign;
  if (!c) return { alerts: bundle.alerts || [], createdCount: 0 };

  const today = referenceDate || new Date().toISOString().slice(0, 10);
  const existing = Array.isArray(bundle.alerts) ? [...bundle.alerts] : [];
  const existingTypes = new Set(existing.map((a) => a.alert_type));
  let maxId = existing.reduce((max, a) => Math.max(max, Number(a.id || 0)), 0);
  const baseIdSeed = Number(c.id || 1) * 1000;
  if (maxId < baseIdSeed) maxId = baseIdSeed;

  let createdCount = 0;

  function queueAlert(alertType, severity, description) {
    if (existingTypes.has(alertType)) return;
    existingTypes.add(alertType);
    maxId += 1;
    createdCount += 1;
    existing.unshift({
      id: maxId,
      campaign_id: Number(c.id),
      campaign_name: c.name,
      platform_id: Number(c.platform_id),
      platform_name: c.platform?.name || "Unknown",
      alert_type: alertType,
      title: ALERT_TITLES[alertType] || alertType,
      description,
      severity,
      is_read: false,
      created_at: new Date().toISOString(),
    });
  }

  const metrics = bundle.metrics || [];
  let impressions = 0;
  let clicks = 0;
  let conversions = 0;
  let spend = 0;
  let revenue = 0;
  for (const m of metrics) {
    impressions += Number(m.impressions || 0);
    clicks += Number(m.clicks || 0);
    conversions += Number(m.conversions || 0);
    spend += Number(m.spend || 0);
    revenue += Number(m.revenue || 0);
  }

  const totals = computeMetricTotals({
    impressions,
    clicks,
    conversions,
    spend,
    revenue: metrics.length > 0 ? revenue : null,
  });
  const totalBudget = Number(c.total_budget || 0);
  const utilPct = calculateBudgetUtilization(Number(totals.spend), totalBudget);

  if ((c.status === "active" || c.status === "paused") && metrics.length === 0) {
    queueAlert(
      "no_performance_data",
      "info",
      `Campaign '${c.name}' is '${c.status}' but has no recorded performance metrics yet.`
    );
  }

  const todayMs = Date.parse(`${today}T00:00:00Z`);
  const endMs = Date.parse(`${c.end_date}T00:00:00Z`);
  const daysRemaining = Math.round((endMs - todayMs) / (1000 * 60 * 60 * 24));
  if (c.status === "active" && daysRemaining >= 0 && daysRemaining <= 5) {
    const sev = daysRemaining <= 2 ? "warning" : "info";
    const dayLabel = daysRemaining === 0 ? "today" : `in ${daysRemaining} day(s)`;
    queueAlert(
      "ending_soon",
      sev,
      `Active campaign '${c.name}' ends ${dayLabel} (${c.end_date}).`
    );
  }

  if (metrics.length > 0) {
    const warnPct = Number(thresholds?.budget_warning_pct ?? 85);
    const critPct = Number(thresholds?.budget_critical_pct ?? 100);
    const lowCtr = Number(thresholds?.low_ctr_threshold ?? 1);
    const highCpa = Number(thresholds?.high_cpa_threshold ?? 55);
    const highSpend = Number(thresholds?.high_spend_threshold ?? 200);

    if (utilPct >= critPct) {
      queueAlert(
        "budget_exhausted",
        "critical",
        `Campaign '${c.name}' has spent ${totals.spend} (${utilPct.toFixed(1)}% of ${fmt2(totalBudget)} total budget), reaching or exceeding ${critPct.toFixed(0)}%.`
      );
    } else if (utilPct >= warnPct) {
      queueAlert(
        "overspend",
        "warning",
        `Campaign '${c.name}' has spent ${totals.spend} (${utilPct.toFixed(1)}% of ${fmt2(totalBudget)} total budget), exceeding the ${warnPct.toFixed(0)}% threshold.`
      );
    }

    if (
      Number(totals.spend) >= highSpend &&
      (totals.conversions === 0 || Number(totals.conversion_rate_pct) < 1.0)
    ) {
      queueAlert(
        "high_spend_low_conversions",
        "warning",
        `Campaign '${c.name}' spent ${totals.spend} with ${totals.conversions} conversion(s) (${totals.conversion_rate_pct}% conversion rate).`
      );
    }

    if (totals.impressions >= 1000 && Number(totals.ctr_pct) < lowCtr) {
      queueAlert(
        "low_ctr",
        "info",
        `Campaign '${c.name}' CTR is ${totals.ctr_pct}% across ${totals.impressions.toLocaleString("en-US")} impressions (below ${lowCtr.toFixed(2)}% benchmark).`
      );
    }

    if (totals.conversions > 0 && totals.cpa !== null && Number(totals.cpa) > highCpa) {
      queueAlert(
        "high_cpa",
        "warning",
        `Campaign '${c.name}' CPA is ${totals.cpa}, exceeding the ${highCpa.toFixed(2)} target.`
      );
    }
  }

  return { alerts: existing, createdCount };
}

export function computeReportsSummary(bundles, filters = {}) {
  const date_range = validateDateRange(filters.startDate, filters.endDate);
  const comparison = computeCampaignComparison(bundles, filters);
  const perf = computeCampaignPerformance(bundles, filters);
  const rows = aggregateCampaignBundles(bundles, filters);

  const platformBuckets = new Map();
  let totalBudget = 0;
  let totalSpend = 0;
  let hasMetricRows = false;
  let includesSimulated = false;

  for (const r of rows) {
    const rowHasMetrics = r.metric_rows > 0;
    hasMetricRows = hasMetricRows || rowHasMetrics;
    includesSimulated = includesSimulated || r.has_simulated;
    totalBudget += r.total_budget;
    totalSpend += r.spend;

    if (!platformBuckets.has(r.platform_id)) {
      platformBuckets.set(r.platform_id, {
        platform_id: r.platform_id,
        platform_code: r.platform_code,
        platform_name: r.platform_name,
        campaign_count: 0,
        active_campaign_count: 0,
        total_budget: 0,
        total_spend: 0,
        impressions: 0,
        clicks: 0,
        conversions: 0,
        revenue: 0,
        has_metrics: false,
      });
    }
    const b = platformBuckets.get(r.platform_id);
    b.campaign_count += 1;
    if (r.status === "active") b.active_campaign_count += 1;
    b.total_budget += r.total_budget;
    b.total_spend += r.spend;
    b.impressions += r.impressions;
    b.clicks += r.clicks;
    b.conversions += r.conversions;
    b.revenue += rowHasMetrics ? r.revenue : 0;
    b.has_metrics = b.has_metrics || rowHasMetrics;
  }

  const platform_reports = [];
  const by_platform = [];

  for (const b of Array.from(platformBuckets.values()).sort((a, x) =>
    a.platform_name.localeCompare(x.platform_name)
  )) {
    const pBudget = fmt2(b.total_budget);
    const pSpend = fmt2(b.total_spend);
    const pRem = fmt2(b.total_budget - b.total_spend);
    const pUtil = fmt2(calculateBudgetUtilization(b.total_spend, b.total_budget));
    const pTotals = computeMetricTotals({
      impressions: b.impressions,
      clicks: b.clicks,
      conversions: b.conversions,
      spend: b.total_spend,
      revenue: b.has_metrics ? b.revenue : null,
    });

    platform_reports.push({
      platform_id: b.platform_id,
      platform_code: b.platform_code,
      platform_name: b.platform_name,
      campaign_count: b.campaign_count,
      active_campaign_count: b.active_campaign_count,
      total_budget: pBudget,
      total_spend: pSpend,
      remaining_budget: pRem,
      budget_utilization_pct: pUtil,
      impressions: pTotals.impressions,
      clicks: pTotals.clicks,
      conversions: pTotals.conversions,
      ctr_pct: pTotals.ctr_pct,
      cpc: pTotals.cpc,
      cpa: pTotals.cpa,
      conversion_rate_pct: pTotals.conversion_rate_pct,
      revenue: pTotals.revenue,
      roas: pTotals.roas,
      roas_available: pTotals.roas_available,
      roas_note: pTotals.roas_note,
    });

    by_platform.push({
      platform_id: b.platform_id,
      platform_code: b.platform_code,
      platform_name: b.platform_name,
      total_budget: pBudget,
      total_spend: pSpend,
      remaining_budget: pRem,
      budget_utilization_pct: pUtil,
    });
  }

  const by_campaign = comparison.campaigns.map((c) => ({
    campaign_id: c.campaign_id,
    campaign_name: c.campaign_name,
    platform_name: c.platform_name,
    status: c.status,
    total_budget: c.total_budget,
    total_spend: c.spend,
    remaining_budget: c.remaining_budget,
    budget_utilization_pct: c.budget_utilization_pct,
  }));

  const daily_trend = perf.series.map((d) => ({
    recorded_date: d.recorded_date,
    spend: d.spend,
    impressions: d.impressions,
    clicks: d.clicks,
    conversions: d.conversions,
  }));

  return {
    campaign_reports: comparison.campaigns,
    platform_reports,
    spending_report: {
      total_budget: fmt2(totalBudget),
      total_spend: fmt2(totalSpend),
      remaining_budget: fmt2(totalBudget - totalSpend),
      budget_utilization_pct: fmt2(calculateBudgetUtilization(totalSpend, totalBudget)),
      by_platform,
      by_campaign,
      daily_trend,
    },
    includes_simulated_data: includesSimulated,
    data_source_note: buildDataSourceNote(hasMetricRows, includesSimulated, "reports"),
    date_range,
  };
}

function escapeCsvCell(val) {
  if (val === null || val === undefined) return "";
  const str = String(val);
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function toCsv(rows) {
  return rows.map((row) => row.map(escapeCsvCell).join(",")).join("\n") + "\n";
}

function formatRangeLabel(startDate, endDate) {
  if (startDate && endDate) return `${startDate}_to_${endDate}`;
  if (startDate) return `from_${startDate}`;
  if (endDate) return `until_${endDate}`;
  return "all_dates";
}

export function generateReportCsvData(bundles, reportType, filters = {}) {
  const report = computeReportsSummary(bundles, filters);
  const rangeLabel = formatRangeLabel(filters.startDate, filters.endDate);

  if (reportType === "campaigns") {
    const filename = `adpilot_campaign_performance_${rangeLabel}.csv`;
    const rows = [
      [
        "campaign_id",
        "campaign_name",
        "platform",
        "status",
        "total_budget",
        "total_spend",
        "remaining_budget",
        "budget_utilization_pct",
        "impressions",
        "clicks",
        "conversions",
        "ctr_pct",
        "cpc",
        "cpa",
        "conversion_rate_pct",
        "revenue",
        "roas",
        "roas_status",
        "is_simulated",
        "date_range",
      ],
      ...report.campaign_reports.map((r) => [
        r.campaign_id,
        r.campaign_name,
        r.platform_name,
        r.status,
        r.total_budget,
        r.spend,
        r.remaining_budget,
        r.budget_utilization_pct,
        r.impressions,
        r.clicks,
        r.conversions,
        r.ctr_pct,
        r.cpc ?? "",
        r.cpa ?? "",
        r.conversion_rate_pct,
        r.revenue,
        r.roas ?? "",
        r.roas_available ? "available" : "unavailable",
        r.includes_simulated_data ? "true" : "false",
        rangeLabel,
      ]),
    ];
    return { filename, csvText: toCsv(rows) };
  }

  if (reportType === "platforms") {
    const filename = `adpilot_platform_performance_${rangeLabel}.csv`;
    const rows = [
      [
        "platform_id",
        "platform_code",
        "platform_name",
        "campaign_count",
        "total_budget",
        "total_spend",
        "remaining_budget",
        "budget_utilization_pct",
        "impressions",
        "clicks",
        "conversions",
        "ctr_pct",
        "cpc",
        "cpa",
        "revenue",
        "roas",
        "roas_status",
        "includes_simulated_data",
        "date_range",
      ],
      ...report.platform_reports.map((r) => [
        r.platform_id,
        r.platform_code,
        r.platform_name,
        r.campaign_count,
        r.total_budget,
        r.total_spend,
        r.remaining_budget,
        r.budget_utilization_pct,
        r.impressions,
        r.clicks,
        r.conversions,
        r.ctr_pct,
        r.cpc ?? "",
        r.cpa ?? "",
        r.revenue,
        r.roas ?? "",
        r.roas_available ? "available" : "unavailable",
        report.includes_simulated_data ? "true" : "false",
        rangeLabel,
      ]),
    ];
    return { filename, csvText: toCsv(rows) };
  }

  if (reportType === "spending") {
    const filename = `adpilot_spending_summary_${rangeLabel}.csv`;
    const sp = report.spending_report;
    const rows = [
      [
        "scope",
        "name",
        "platform",
        "status",
        "total_budget",
        "total_spend",
        "remaining_budget",
        "budget_utilization_pct",
        "date_range",
        "includes_simulated_data",
      ],
      [
        "overall_total",
        "All Filtered Campaigns",
        "All",
        "all",
        sp.total_budget,
        sp.total_spend,
        sp.remaining_budget,
        sp.budget_utilization_pct,
        rangeLabel,
        report.includes_simulated_data ? "true" : "false",
      ],
      ...sp.by_platform.map((p) => [
        "platform",
        p.platform_name,
        p.platform_name,
        "active_or_mixed",
        p.total_budget,
        p.total_spend,
        p.remaining_budget,
        p.budget_utilization_pct,
        rangeLabel,
        report.includes_simulated_data ? "true" : "false",
      ]),
      ...sp.by_campaign.map((c) => [
        "campaign",
        c.campaign_name,
        c.platform_name,
        c.status,
        c.total_budget,
        c.total_spend,
        c.remaining_budget,
        c.budget_utilization_pct,
        rangeLabel,
        report.includes_simulated_data ? "true" : "false",
      ]),
    ];
    return { filename, csvText: toCsv(rows) };
  }

  throw new Error(`Unsupported report type '${reportType}'.`);
}

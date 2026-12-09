import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";

import {
  fetchAnalyticsOverview,
  fetchBudgetSummary,
  fetchCampaignComparison,
  fetchCampaignPerformance,
} from "../src/api/analytics";
import { addCampaignMetric, createCampaign } from "../src/api/campaigns";
import { storageStore } from "../src/local/storageStore";
import AnalyticsView from "../src/views/AnalyticsView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

describe("Analytics Local-First engine and AnalyticsView", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("computes overview, daily performance, comparison, and budget summary locally with filters", async () => {
    const c = await createCampaign({
      name: "Google Search Alpha",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "100.00",
      start_date: "2026-11-01",
      end_date: "2026-11-30",
    });
    await addCampaignMetric(c.id, {
      recorded_date: "2026-11-10",
      impressions: 5000,
      clicks: 200,
      conversions: 20,
      spend: "900.00",
      revenue: "0.00",
      is_simulated: true,
    });

    const filters = { startDate: "2026-11-01", endDate: "2026-11-30", platform: "google_ads" };
    const [overview, perf, comp, budget] = await Promise.all([
      fetchAnalyticsOverview(filters),
      fetchCampaignPerformance(filters),
      fetchCampaignComparison(filters),
      fetchBudgetSummary(filters),
    ]);

    expect(overview.total_spend).toBe("900.00");
    expect(overview.roas_available).toBe(false);
    expect(perf.series).toHaveLength(1);
    expect(comp.campaigns[0].budget_utilization_pct).toBe("90.00");
    expect(budget.overspending_campaigns).toHaveLength(1);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("displays clear error state when local workspace key is locked", async () => {
    storageStore.clearActiveSessionKey();
    const wrapper = mount(AnalyticsView, {
      global: { stubs: { PerformanceChart: true, BudgetUtilizationChart: true } },
    });
    await waitForCondition(() => wrapper.text().includes("Google Search Alpha"));

    expect(wrapper.text()).toContain("Could not load analytics");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("renders calculated KPIs, simulated notice, overspend alerts, and comparison rows", async () => {
    const c = await createCampaign({
      name: "Google Search Alpha",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "100.00",
      start_date: "2026-11-01",
      end_date: "2026-11-30",
    });
    await addCampaignMetric(c.id, {
      recorded_date: "2026-11-10",
      impressions: 10000,
      clicks: 300,
      conversions: 25,
      spend: "900.00",
      revenue: "0.00",
      is_simulated: true,
    });

    const wrapper = mount(AnalyticsView, {
      global: { stubs: { PerformanceChart: true, BudgetUtilizationChart: true } },
    });
    await waitForCondition(() => wrapper.text().includes("Google Search Alpha"));

    expect(wrapper.text()).toContain("Simulated Advertising Data");
    expect(wrapper.text()).toContain("$900.00");
    expect(wrapper.text()).toContain("90.0%");
    expect(wrapper.text()).toContain("Unavailable");
    expect(wrapper.text()).toContain("High Budget Utilization");
    expect(wrapper.text()).toContain("Google Search Alpha");
    expect(fetch).not.toHaveBeenCalled();
  });
});

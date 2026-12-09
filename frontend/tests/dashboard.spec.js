import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { addCampaignMetric, createCampaign } from "../src/api/campaigns";
import { storageStore } from "../src/local/storageStore";
import DashboardView from "../src/views/DashboardView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

describe("DashboardView Local-First Analytics integration", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("shows honest error state when local workspace key is locked without placeholder fallback", async () => {
    storageStore.clearActiveSessionKey();
    const wrapper = mount(DashboardView, {
      global: {
        stubs: { RouterLink: true, PerformanceChart: true, BudgetUtilizationChart: true },
      },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("Could not load dashboard analytics");
    expect(wrapper.text()).not.toContain("Q4 Search - High Intent SaaS Leads");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("renders local analytics KPIs, simulated notice, top campaigns, and budget limit alerts", async () => {
    const c = await createCampaign({
      name: "Live Local Top Search",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "2000.00",
      daily_budget: "200.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(c.id, {
      recorded_date: "2026-12-01",
      impressions: 25000,
      clicks: 900,
      conversions: 90,
      spend: "1800.00",
      revenue: "5400.00",
      is_simulated: true,
    });

    const wrapper = mount(DashboardView, {
      global: {
        stubs: {
          RouterLink: { template: "<a><slot /></a>" },
          PerformanceChart: true,
          BudgetUtilizationChart: true,
        },
      },
    });
    await waitForCondition(() => wrapper.text().includes("Live Local Top Search"));

    expect(wrapper.text()).toContain("Simulated Advertising Data Included");
    expect(wrapper.text()).toContain("$2,000.00");
    expect(wrapper.text()).toContain("$1,800.00");
    expect(wrapper.text()).toContain("90.0%");
    expect(wrapper.text()).toContain("3.00x");
    expect(wrapper.text()).toContain("Live Local Top Search");
    expect(wrapper.text()).toContain("Approaching Budget Limit");
    expect(wrapper.text()).not.toContain("Summer Product Promotion – Demo");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("shows empty actual-campaign state alongside Demo Campaign Preview when no real campaigns exist", async () => {
    const wrapper = mount(DashboardView, {
      global: {
        stubs: {
          RouterLink: { template: "<a><slot /></a>" },
          PerformanceChart: true,
          BudgetUtilizationChart: true,
          Line: true,
          Bar: true,
          Doughnut: true,
        },
      },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("No real campaigns yet");
    expect(wrapper.text()).toContain("Summer Product Promotion – Demo");
    expect(wrapper.text()).toContain("DEMO DATA");
    expect(wrapper.text()).toContain("₹50,000");
    expect(fetch).not.toHaveBeenCalled();
  });
});

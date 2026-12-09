import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { addCampaignMetric, createCampaign } from "../src/api/campaigns";
import { storageStore } from "../src/local/storageStore";
import ReportsView from "../src/views/ReportsView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

describe("ReportsView Local-First rendering, filters, CSV download, and states", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:mock-csv"),
      revokeObjectURL: vi.fn(),
    });
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("shows error state when workspace is locked", async () => {
    storageStore.clearActiveSessionKey();
    const wrapper = mount(ReportsView, {
      global: { stubs: { PerformanceChart: true, BudgetUtilizationChart: true } },
    });
    await flushPromises();

    expect(wrapper.text()).toContain("Could not load reports");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("renders campaign, platform, and spending reports, filters, and downloads CSV locally", async () => {
    const camp = await createCampaign({
      name: "Winter Search Launch",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "2000.00",
      daily_budget: "100.00",
      start_date: "2026-11-01",
      end_date: "2026-11-30",
    });
    await addCampaignMetric(camp.id, {
      recorded_date: "2026-11-10",
      impressions: 10000,
      clicks: 400,
      conversions: 40,
      spend: "800.00",
      revenue: "3200.00",
      is_simulated: true,
    });

    const wrapper = mount(ReportsView, {
      global: { stubs: { PerformanceChart: true, BudgetUtilizationChart: true } },
    });
    await waitForCondition(() => wrapper.text().includes("Winter Search Launch"));

    expect(wrapper.text()).toContain("Simulated Advertising Data Included");
    expect(wrapper.text()).toContain("Winter Search Launch");
    expect(wrapper.text()).toContain("Google Ads");
    expect(wrapper.text()).toContain("4.00x");

    await wrapper.find('input[aria-label="Report start date"]').setValue("2026-11-01");
    await wrapper.find('input[aria-label="Report end date"]').setValue("2026-11-30");
    await wrapper.find('select[aria-label="Report platform filter"]').setValue("google_ads");
    await wrapper.find(".toolbar .btn-primary").trigger("click");
    await waitForCondition(
      () =>
        wrapper.text().includes("Winter Search Launch") &&
        !wrapper.find(".export-buttons button").element.disabled
    );

    const exportBtns = wrapper.findAll(".export-buttons button");
    await exportBtns[0].trigger("click");
    await waitForCondition(() =>
      wrapper.text().includes("Exported adpilot_campaign_performance_2026-11-01_to_2026-11-30.csv")
    );

    expect(wrapper.text()).toContain(
      "Exported adpilot_campaign_performance_2026-11-01_to_2026-11-30.csv"
    );
    expect(fetch).not.toHaveBeenCalled();
  });
});

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { mount } from "@vue/test-utils";
import { addCampaignMetric, createCampaign } from "../src/api/campaigns";
import AlertsView from "../src/views/AlertsView.vue";
import {
  setupLocalTestWorkspace,
  teardownLocalTestWorkspace,
  waitForCondition,
} from "./localTestHarness";

describe("AlertsView Local-First listing, filtering, and read persistence", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("displays empty alert state when no campaigns or alerts exist", async () => {
    const wrapper = mount(AlertsView);
    await waitForCondition(() => wrapper.text().includes("No alerts found"));

    expect(wrapper.text()).toContain("No alerts found");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("evaluates critical overspend alerts locally, filters by severity, and toggles read state", async () => {
    const camp = await createCampaign({
      name: "Flash Sale Promo",
      platform_id: 2,
      objective: "conversions",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "100.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(camp.id, {
      recorded_date: "2026-12-03",
      impressions: 5000,
      clicks: 150,
      conversions: 10,
      spend: "1050.00",
      revenue: "1800.00",
      is_simulated: true,
    });

    const wrapper = mount(AlertsView);
    await waitForCondition(() => wrapper.text().includes("Budget Exhausted (100%+)"));

    expect(wrapper.text()).toContain("Budget Exhausted (100%+)");
    expect(wrapper.text()).toContain("Flash Sale Promo");
    expect(wrapper.text()).toContain("3 unread across workspace");

    await wrapper.find('select[aria-label="Filter by severity"]').setValue("critical");
    await waitForCondition(() => wrapper.text().includes("1 matching alert(s)"));
    expect(wrapper.text()).toContain("Budget Exhausted (100%+)");

    await wrapper.find(".alert-actions button").trigger("click");
    await waitForCondition(() => wrapper.text().includes("Mark Unread"));

    expect(wrapper.text()).toContain("Mark Unread");
    expect(wrapper.text()).toContain("2 unread across workspace");
    expect(fetch).not.toHaveBeenCalled();
  });
});

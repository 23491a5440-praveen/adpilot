import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { addCampaignMetric, createCampaign } from "../src/api/campaigns";
import OptimizerView from "../src/views/OptimizerView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

describe("OptimizerView Local-First recommendations and budget summary", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("computes allocation summary, rule-based recommendations, safety notice, and campaign inspector locally", async () => {
    const winner = await createCampaign({
      name: "Winner Search",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "100.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(winner.id, {
      recorded_date: "2026-12-02",
      impressions: 10000,
      clicks: 450,
      conversions: 35,
      spend: "450.00",
      revenue: "2250.00",
      is_simulated: true,
    });

    const struggling = await createCampaign({
      name: "Struggling Video",
      platform_id: 3,
      objective: "awareness",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "100.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(struggling.id, {
      recorded_date: "2026-12-02",
      impressions: 10000,
      clicks: 40,
      conversions: 0,
      spend: "300.00",
      revenue: "0.00",
      is_simulated: true,
    });

    const wrapper = mount(OptimizerView);
    await waitForCondition(() => wrapper.text().includes("Winner Search"));

    expect(wrapper.text()).toContain("Advisory Recommendations Only");
    expect(wrapper.text()).toContain("$2,000.00");
    expect(wrapper.text()).toContain("Winner Search");
    expect(wrapper.text()).toContain("Struggling Video");

    // Inspect second campaign via Inspect button
    const inspectButtons = wrapper.findAll("button.btn-sm");
    await inspectButtons[1].trigger("click");
    await waitForCondition(() => wrapper.text().includes("Struggling Video"));

    expect(wrapper.text()).toContain("Struggling Video");
    expect(fetch).not.toHaveBeenCalled();
  });
});

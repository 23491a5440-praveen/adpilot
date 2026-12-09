import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";

import {
  addCampaignMetric,
  createCampaign,
  deleteCampaign,
  getCampaign,
  listCampaigns,
  updateCampaign,
} from "../src/api/campaigns";
import { storageStore } from "../src/local/storageStore";
import CampaignsView from "../src/views/CampaignsView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

describe("Campaign Local-First CRUD & CampaignsView workflows", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("supports create, list filter/search, get, update, metric logging, and delete in local folder", async () => {
    const created = await createCampaign({
      name: "Q4 Search - SaaS Growth",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "5000.00",
      daily_budget: "250.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });

    expect(created.id).toBe(1);
    const list = await listCampaigns({ search: "SaaS" });
    expect(list.items).toHaveLength(1);

    const fetched = await getCampaign(created.id);
    expect(fetched.name).toBe("Q4 Search - SaaS Growth");

    const updated = await updateCampaign(created.id, { status: "paused" });
    expect(updated.status).toBe("paused");

    const metric = await addCampaignMetric(created.id, {
      recorded_date: "2026-12-02",
      impressions: 1200,
      clicks: 60,
      conversions: 6,
      spend: "90.00",
      revenue: "360.00",
    });
    expect(metric.spend).toBe("90.00");

    await deleteCampaign(created.id);
    expect((await listCampaigns()).items).toHaveLength(0);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("renders error state when workspace folder is locked and recovers once unlocked", async () => {
    await createCampaign({
      name: "Recovered Campaign",
      platform_id: 1,
      objective: "traffic",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "50.00",
      start_date: "2026-12-01",
      end_date: "2026-12-20",
    });

    // Simulate locked workspace key
    const dek = await storageStore.getActiveSessionKey("user_account_001");
    storageStore.clearActiveSessionKey();

    const wrapper = mount(CampaignsView);
    await flushPromises();

    expect(wrapper.text()).toContain("Could not load campaigns");

    await storageStore.setActiveSessionKey(dek, "user_account_001");
    await wrapper.find(".state-box.error button.btn-primary").trigger("click");
    await waitForCondition(() => wrapper.text().includes("Recovered Campaign"));

    expect(wrapper.text()).toContain("Recovered Campaign");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("creates, edits, logs metrics, and deletes a campaign cleanly in CampaignsView", async () => {
    const wrapper = mount(CampaignsView);
    await waitForCondition(() => wrapper.text().includes("No campaigns found"));
    expect(wrapper.text()).toContain("No campaigns found");

    // --- CREATE ---
    await wrapper.find(".toolbar .btn-primary").trigger("click");
    await wrapper.find('input[placeholder="e.g. Winter Search Launch"]').setValue("Q4 Search - SaaS Growth");
    await wrapper.find("form.modal-form").trigger("submit");
    await waitForCondition(
      () =>
        wrapper.text().includes('Campaign "Q4 Search - SaaS Growth" created successfully.') &&
        wrapper.find('button[aria-label="Edit Q4 Search - SaaS Growth"]').exists()
    );

    expect(wrapper.text()).toContain('Campaign "Q4 Search - SaaS Growth" created successfully.');

    // --- EDIT ---
    await wrapper.find('button[aria-label="Edit Q4 Search - SaaS Growth"]').trigger("click");
    await waitForCondition(() => wrapper.find('input[placeholder="e.g. Winter Search Launch"]').exists());

    const nameInput = wrapper.find('input[placeholder="e.g. Winter Search Launch"]');
    await nameInput.setValue("Q4 Search - Updated");
    await wrapper.find("form.modal-form").trigger("submit");
    await waitForCondition(
      () =>
        wrapper.text().includes('Campaign "Q4 Search - Updated" updated successfully.') &&
        wrapper.find('button[aria-label="Delete Q4 Search - Updated"]').exists()
    );

    expect(wrapper.text()).toContain('Campaign "Q4 Search - Updated" updated successfully.');

    // --- DELETE (cancel first, then confirm) ---
    await wrapper.find('button[aria-label="Delete Q4 Search - Updated"]').trigger("click");
    expect(wrapper.text()).toContain("Are you sure you want to delete");

    const cancelBtn = wrapper.findAll(".modal-actions button").find((b) => b.text() === "Cancel");
    await cancelBtn.trigger("click");
    expect(wrapper.text()).toContain("Q4 Search - Updated");

    await wrapper.find('button[aria-label="Delete Q4 Search - Updated"]').trigger("click");
    await wrapper.find("button.btn-danger").trigger("click");
    await waitForCondition(() => wrapper.text().includes("No campaigns found"));

    expect(wrapper.text()).toContain('Campaign "Q4 Search - Updated" deleted.');
    expect(wrapper.text()).toContain("No campaigns found");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("validates budgets/dates client-side inside CampaignFormModal", async () => {
    const wrapper = mount(CampaignsView);
    await flushPromises();

    await wrapper.find(".toolbar .btn-primary").trigger("click");
    await wrapper.find('input[placeholder="e.g. Winter Search Launch"]').setValue("Validation Test");
    const numberInputs = wrapper.findAll('input[type="number"]');
    await numberInputs[0].setValue("100.00");
    await numberInputs[1].setValue("200.00");
    await wrapper.find("form.modal-form").trigger("submit");

    expect(wrapper.text()).toContain("Daily budget must not exceed total budget.");
    expect(fetch).not.toHaveBeenCalled();
  });
});

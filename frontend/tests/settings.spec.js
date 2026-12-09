import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { applyDisplayPreferences } from "../src/utils/formatters";
import SettingsView from "../src/views/SettingsView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

describe("SettingsView Local-First preferences, thresholds, platforms, and backups", () => {
  beforeEach(async () => {
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:mock-backup"),
      revokeObjectURL: vi.fn(),
    });
    await setupLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
    applyDisplayPreferences({ currency: "USD", date_format: "YYYY-MM-DD" });
  });

  it("loads local settings, validates warning < critical threshold, persists changes, and toggles platform", async () => {
    const wrapper = mount(SettingsView);
    await waitForCondition(() => wrapper.text().includes("Google Ads"));

    expect(wrapper.find('select[aria-label="Currency preference"]').element.value).toBe("INR");
    expect(wrapper.text()).toContain("Google Ads");
    expect(wrapper.text()).toContain("YouTube");
    expect(wrapper.text()).toContain("local-first-static");
    expect(wrapper.text()).toContain("Local-First Engine");

    await wrapper.find('input[aria-label="Budget warning percentage"]').setValue("110");
    await wrapper.find("form.settings-form").trigger("submit");
    expect(wrapper.text()).toContain(
      "Budget warning threshold must be lower than budget critical threshold."
    );

    await wrapper.find('input[aria-label="Budget warning percentage"]').setValue("80");
    await wrapper.find("form.settings-form").trigger("submit");
    await waitForCondition(() =>
      wrapper.text().includes("Preferences and alert thresholds saved persistently.")
    );

    expect(wrapper.text()).toContain("Preferences and alert thresholds saved persistently.");

    const toggleButtons = wrapper.findAll("table button.btn-sm");
    await toggleButtons[2].trigger("click");
    await waitForCondition(() => wrapper.text().includes("Enable"));

    expect(wrapper.text()).toContain("Enable");
    expect(fetch).not.toHaveBeenCalled();
  });
});

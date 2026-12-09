import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";
import { apiRequest } from "../src/api/client";
import AppSidebar from "../src/components/layout/AppSidebar.vue";
import AppTopbar from "../src/components/layout/AppTopbar.vue";
import { registerLocalAccount } from "../src/local/localRepository";
import { storageStore } from "../src/local/storageStore";
import { attachAuthGuards, routes } from "../src/router";
import { authStore } from "../src/stores/auth";
import ForgotPasswordView from "../src/views/ForgotPasswordView.vue";
import LoginView from "../src/views/LoginView.vue";
import RegisterView from "../src/views/RegisterView.vue";
import { setupLocalTestWorkspace, teardownLocalTestWorkspace, waitForCondition } from "./localTestHarness";

function createTestRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes,
  });
  return attachAuthGuards(router);
}

describe("Stage 9C Local-First Authentication, Recovery & Route Protection", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:mock-key"),
      revokeObjectURL: vi.fn(),
    });
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("validates login form, rejects wrong local password, and unlocks encrypted session on success", async () => {
    await setupLocalTestWorkspace({
      email: "priya@adpilot.local",
      fullName: "Priya Nair",
      password: "CorrectPass123",
      createAccount: true,
    });
    authStore.clearSession("Your session has expired. Please sign in again.");
    storageStore.clearActiveSessionKey();

    const router = createTestRouter();
    await router.push("/login?expired=1&redirect=/campaigns");
    await router.isReady();

    const wrapper = mount(LoginView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.find(".adpilot-logo svg.logo-mark").exists()).toBe(true);
    expect(wrapper.text()).toContain("AdPilot");
    expect(wrapper.text()).toContain("session has expired");

    await wrapper.find("#login-email").setValue("not-an-email");
    await wrapper.find("form").trigger("submit.prevent");
    expect(wrapper.text()).toContain("Please enter a valid email address.");

    await wrapper.find("#login-email").setValue("priya@adpilot.local");
    await wrapper.find("#login-password").setValue("WrongPass1");
    await wrapper.find("form").trigger("submit.prevent");
    await waitForCondition(() => wrapper.text().includes("Invalid email or password."));
    expect(wrapper.text()).toContain("Invalid email or password.");
    expect(authStore.isAuthenticated.value).toBe(false);

    await wrapper.find("#login-password").setValue("CorrectPass123");
    await wrapper.find("form").trigger("submit.prevent");
    await waitForCondition(
      () => authStore.isAuthenticated.value && router.currentRoute.value.fullPath === "/campaigns"
    );

    expect(authStore.isAuthenticated.value).toBe(true);
    expect(authStore.currentUser.value?.email).toBe("priya@adpilot.local");
    expect(router.currentRoute.value.fullPath).toBe("/campaigns");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("displays privacy disclosure, validates password rules on RegisterView, and reveals Local Recovery Key", async () => {
    await setupLocalTestWorkspace({ createAccount: false });
    const router = createTestRouter();
    await router.push("/register");
    await router.isReady();

    const wrapper = mount(RegisterView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.text()).toContain("stored locally on your device");
    expect(wrapper.text()).toContain("Keep a backup of this folder");

    await wrapper.find("#register-name").setValue("Rohan Mehta");
    await wrapper.find("#register-email").setValue("rohan@adpilot.local");
    await wrapper.find("#register-password").setValue("onlyletters");
    await wrapper.find("#register-confirm-password").setValue("onlyletters");
    await wrapper.find("form").trigger("submit.prevent");
    expect(wrapper.text()).toContain("letters and numbers");

    await wrapper.find("#register-password").setValue("StrongPass123");
    await wrapper.find("#register-confirm-password").setValue("DifferentPass123");
    await wrapper.find("form").trigger("submit.prevent");
    expect(wrapper.text()).toContain("Passwords do not match.");

    await wrapper.find("#register-confirm-password").setValue("StrongPass123");
    await wrapper.find("form").trigger("submit.prevent");
    await waitForCondition(() => authStore.isAuthenticated.value && wrapper.text().includes("ADPILOT-"));

    expect(authStore.isAuthenticated.value).toBe(true);
    expect(authStore.currentUser.value?.full_name).toBe("Rohan Mehta");
    expect(wrapper.text()).toContain("Save Your Local Recovery Key");
    expect(wrapper.text()).toContain("ADPILOT-");

    await wrapper.find("button.auth-submit-btn").trigger("click");
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("enforces router guards for protected and guest-only routes", async () => {
    const router = createTestRouter();

    await router.push("/analytics");
    expect(router.currentRoute.value.path).toBe("/login");
    expect(router.currentRoute.value.query.redirect).toBe("/analytics");

    authStore.setSession({
      access_token: "active-local",
      user: { id: 1, account_id: "user_account_001", full_name: "Demo User", email: "demo@adpilot.local" },
    });
    await router.push("/login");
    expect(router.currentRoute.value.path).toBe("/");

    await router.push("/unknown-route");
    expect(router.currentRoute.value.path).toBe("/");

    authStore.clearSession("");
    await router.push("/unknown-route");
    expect(router.currentRoute.value.path).toBe("/login");
  });

  it("blocks external HTTP apiRequest transmission in Local-First mode", async () => {
    await expect(apiRequest("/campaigns")).rejects.toThrow("disabled in AdPilot Local-First mode");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("displays authenticated user info in AppTopbar and clears session + encryption key on Sign out", async () => {
    await setupLocalTestWorkspace({
      email: "karan@adpilot.local",
      fullName: "Karan Kapoor",
      password: "Password99",
    });

    const router = createTestRouter();
    await router.push("/");
    await router.isReady();

    const wrapper = mount(AppTopbar, {
      global: { plugins: [router], stubs: { RouterLink: true } },
    });

    expect(wrapper.text()).toContain("KK");
    expect(wrapper.text()).toContain("Karan Kapoor");
    expect(wrapper.text()).toContain("karan@adpilot.local");

    await wrapper.find(".search-input").setValue("Winter");
    await wrapper.find(".search-box").trigger("submit.prevent");
    await flushPromises();
    expect(router.currentRoute.value.path).toBe("/campaigns");
    expect(router.currentRoute.value.query.search).toBe("Winter");

    await wrapper.find(".logout-btn").trigger("click");
    await flushPromises();

    expect(authStore.isAuthenticated.value).toBe(false);
    expect(storageStore.state.unlocked).toBe(false);
    expect(router.currentRoute.value.path).toBe("/login");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("renders custom AdPilot SVG logo and Local-First badge inside AppSidebar", async () => {
    await setupLocalTestWorkspace({
      email: "maya@adpilot.local",
      fullName: "Maya Verma",
      password: "Password99",
    });
    const router = createTestRouter();
    await router.push("/");
    await router.isReady();

    const wrapper = mount(AppSidebar, { global: { plugins: [router] } });
    expect(wrapper.find(".adpilot-logo svg.logo-mark").exists()).toBe(true);
    expect(wrapper.text()).toContain("AdPilot");
    expect(wrapper.text()).toContain("MV");
    expect(wrapper.text()).toContain("Maya Verma");
    expect(wrapper.text()).toContain("Local-First Device Storage");
  });

  it("recovers local password offline on ForgotPasswordView using Local Recovery Key", async () => {
    await setupLocalTestWorkspace({ createAccount: false });
    const reg = await registerLocalAccount({
      full_name: "Offline User",
      email: "offline@adpilot.local",
      password: "OldPassword1",
    });

    const router = createTestRouter();
    await router.push("/forgot-password");
    await router.isReady();

    const wrapper = mount(ForgotPasswordView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.text()).toContain("Local Account Recovery");

    await wrapper.find("#forgot-email").setValue("offline@adpilot.local");
    await wrapper.find("#forgot-recovery-key").setValue(reg.recovery_key);
    await wrapper.find("#forgot-new-password").setValue("NewPassword2");
    await wrapper.find("#forgot-confirm-password").setValue("NewPassword2");
    await wrapper.find("form").trigger("submit.prevent");
    await waitForCondition(() => wrapper.text().includes("Password reset locally inside your AdPilot folder"));

    expect(wrapper.text()).toContain("Password reset locally inside your AdPilot folder");
    expect(fetch).not.toHaveBeenCalled();
  });
});

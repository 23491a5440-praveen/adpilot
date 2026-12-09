import fs from "node:fs";
import path from "node:path";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { createMemoryHistory, createRouter } from "vue-router";

import { logoutUser } from "../src/api/auth";
import { addCampaignMetric, createCampaign, listCampaigns } from "../src/api/campaigns";
import { fetchAnalyticsOverview } from "../src/api/analytics";
import {
  createDirectoryHandleDriver,
  setStorageDriverOverride,
} from "../src/local/fsDriver";
import {
  loginLocalAccount,
  registerLocalAccount,
} from "../src/local/localRepository";
import { storageStore } from "../src/local/storageStore";
import { attachAuthGuards, routes } from "../src/router";
import { authStore } from "../src/stores/auth";
import { createMockDirectoryHandle, teardownLocalTestWorkspace } from "./localTestHarness";

describe("Stage 9F Separate-Folder Multi-User Isolation & Static Hosting Config", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("completes the 10-step User A / User B separate-folder journey with strict isolation and persistence", async () => {
    const folderHandleA = createMockDirectoryHandle("UserA_Laptop");
    const folderHandleB = createMockDirectoryHandle("UserB_Laptop");

    const driverA = createDirectoryHandleDriver(folderHandleA, {
      mode: "fs_access",
      folderName: "UserA_Laptop",
    });
    const driverB = createDirectoryHandleDriver(folderHandleB, {
      mode: "fs_access",
      folderName: "UserB_Laptop",
    });

    // 1-6: User A selects Folder A, registers, creates campaign + metric, logs out
    setStorageDriverOverride(driverA);
    await storageStore.initStorage();

    const authA = await registerLocalAccount({
      full_name: "Alice UserA",
      email: "alice@usera.test",
      password: "UserAPass123",
    });
    authStore.setSession(authA);
    expect(await driverA.dirExists(["Accounts", "user_account_001"])).toBe(true);

    const campA = await createCampaign({
      name: "User A Private Search",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "3500.00",
      daily_budget: "175.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(campA.id, {
      recorded_date: "2026-12-06",
      impressions: 4000,
      clicks: 200,
      conversions: 20,
      spend: "240.00",
      revenue: "960.00",
    });
    expect((await listCampaigns()).items).toHaveLength(1);

    // 7: User A logs out
    await logoutUser();
    expect(authStore.isAuthenticated.value).toBe(false);
    expect(storageStore.state.unlocked).toBe(false);

    // 8-9: User B selects different Folder B, registers, cannot see User A data, creates own campaign
    setStorageDriverOverride(driverB);
    await storageStore.initStorage();

    const authB = await registerLocalAccount({
      full_name: "Bob UserB",
      email: "bob@userb.test",
      password: "UserBPass456",
    });
    authStore.setSession(authB);
    expect(await driverB.dirExists(["Accounts", "user_account_001"])).toBe(true);
    expect((await listCampaigns()).items).toHaveLength(0);

    await createCampaign({
      name: "User B Separate Campaign",
      platform_id: 2,
      objective: "awareness",
      status: "active",
      total_budget: "1800.00",
      daily_budget: "90.00",
      start_date: "2026-12-01",
      end_date: "2026-12-20",
    });
    expect((await listCampaigns()).items[0].name).toBe("User B Separate Campaign");

    await logoutUser();

    // 10: User A returns later to Folder A, logs in, and accesses only User A's persisted data
    setStorageDriverOverride(driverA);
    await storageStore.initStorage();

    const reloginA = await loginLocalAccount({
      email: "alice@usera.test",
      password: "UserAPass123",
    });
    authStore.setSession(reloginA);

    const listA = await listCampaigns();
    expect(listA.items).toHaveLength(1);
    expect(listA.items[0].name).toBe("User A Private Search");

    const overviewA = await fetchAnalyticsOverview();
    expect(overviewA.total_spend).toBe("240.00");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("verifies SPA route table coverage and Cloudflare Pages security headers & Service Worker files", async () => {
    const router = attachAuthGuards(
      createRouter({ history: createMemoryHistory(), routes })
    );

    const expectedPublic = ["/login", "/register", "/forgot-password", "/reset-password"];
    for (const p of expectedPublic) {
      await router.push(p);
      expect(router.currentRoute.value.path).toBe(p);
    }

    const expectedProtected = [
      "/",
      "/campaigns",
      "/analytics",
      "/optimizer",
      "/reports",
      "/alerts",
      "/settings",
    ];
    authStore.setSession({
      access_token: "test-session",
      user: { id: 1, account_id: "user_account_001", full_name: "Route Tester", email: "r@test.local" },
    });
    for (const p of expectedProtected) {
      await router.push(p);
      expect(router.currentRoute.value.path).toBe(p);
    }

    const publicDir = path.resolve(import.meta.dirname, "../public");
    expect(fs.existsSync(path.join(publicDir, "favicon.svg"))).toBe(true);
    expect(fs.existsSync(path.join(publicDir, "sw.js"))).toBe(true);
    expect(fs.existsSync(path.join(publicDir, "_headers"))).toBe(true);
    // Cloudflare Pages native SPA fallback requires no 404.html overriding index fallback
    expect(fs.existsSync(path.join(publicDir, "404.html"))).toBe(false);

    const headersText = fs.readFileSync(path.join(publicDir, "_headers"), "utf8");
    expect(headersText).toContain("X-Frame-Options: DENY");
    expect(headersText).toContain("X-Content-Type-Options: nosniff");
    expect(headersText).toContain("Referrer-Policy: no-referrer");
    expect(headersText).toContain("connect-src 'self'");
    expect(headersText).toContain("/sw.js");
    expect(headersText).toContain("Cache-Control: no-cache, no-store, must-revalidate");
  });
});

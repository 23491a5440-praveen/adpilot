import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";

import { logoutUser } from "../src/api/auth";
import { downloadAccountBackup, restoreValidatedBackup, validateBackupText } from "../src/api/backup";
import { addCampaignMetric, createCampaign, listCampaigns } from "../src/api/campaigns";
import { fetchAnalyticsOverview } from "../src/api/analytics";
import { fetchSettings, saveSettings } from "../src/api/settings";
import {
  createVirtualTreeDriver,
  formatIdbError,
  setStorageDriverOverride,
} from "../src/local/fsDriver";
import { loginLocalAccount, registerLocalAccount } from "../src/local/localRepository";
import { storageStore } from "../src/local/storageStore";
import { attachAuthGuards, routes } from "../src/router";
import { authStore } from "../src/stores/auth";
import RegisterView from "../src/views/RegisterView.vue";
import { teardownLocalTestWorkspace } from "./localTestHarness";

function createMockIndexedDb() {
  const stores = new Map();

  function getStore(name) {
    if (!stores.has(name)) stores.set(name, new Map());
    return stores.get(name);
  }

  return {
    _stores: stores,
    open(dbName) {
      const req = {
        result: null,
        error: null,
        onupgradeneeded: null,
        onsuccess: null,
        onerror: null,
        onblocked: null,
      };
      queueMicrotask(() => {
        const db = {
          objectStoreNames: {
            contains: (storeName) => stores.has(`${dbName}:${storeName}`),
          },
          createObjectStore: (storeName) => {
            getStore(`${dbName}:${storeName}`);
          },
          transaction: (storeName) => {
            const storeMap = getStore(`${dbName}:${storeName}`);
            const tx = {
              oncomplete: null,
              onerror: null,
              onabort: null,
              objectStore: () => ({
                get: (key) => {
                  const getReq = { result: undefined, error: null, onsuccess: null, onerror: null };
                  queueMicrotask(() => {
                    getReq.result = storeMap.has(key) ? structuredClone(storeMap.get(key)) : undefined;
                    getReq.onsuccess?.();
                    tx.oncomplete?.();
                  });
                  return getReq;
                },
                put: (val, key) => {
                  const putReq = { result: key, error: null, onsuccess: null, onerror: null };
                  queueMicrotask(() => {
                    storeMap.set(key, structuredClone(val));
                    putReq.onsuccess?.();
                    tx.oncomplete?.();
                  });
                  return putReq;
                },
                delete: (key) => {
                  const delReq = { result: undefined, error: null, onsuccess: null, onerror: null };
                  queueMicrotask(() => {
                    storeMap.delete(key);
                    delReq.onsuccess?.();
                    tx.oncomplete?.();
                  });
                  return delReq;
                },
              }),
            };
            return tx;
          },
          close: () => {},
        };
        req.result = db;
        req.onupgradeneeded?.();
        req.onsuccess?.();
      });
      return req;
    },
  };
}

describe("Final Deployment: IndexedDB Primary Storage, Error Handling & Isolation", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:mock-idb-backup"),
      revokeObjectURL: vi.fn(),
    });
    try {
      localStorage.clear();
      sessionStorage.clear();
    } catch {
      // ignore
    }
    teardownLocalTestWorkspace();
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("auto-initializes IndexedDB as default primary storage without forcing folder picker", async () => {
    const fakeIdb = createMockIndexedDb();
    vi.stubGlobal("indexedDB", fakeIdb);

    await storageStore.initStorage();

    expect(storageStore.state.initialized).toBe(true);
    expect(storageStore.state.mode).toBe("idb");
    expect(storageStore.isConnected.value).toBe(true);
    expect(storageStore.storageModeLabel.value).toContain("Browser IndexedDB Storage");

    const router = attachAuthGuards(createRouter({ history: createMemoryHistory(), routes }));
    await router.push("/register");
    await router.isReady();

    const wrapper = mount(RegisterView, { global: { plugins: [router] } });
    await flushPromises();
    expect(wrapper.text()).toContain("Local Storage Ready");
    expect(wrapper.text()).toContain("Browser IndexedDB Storage");
    expect(wrapper.text()).toContain("belong only to this browser installation");
  });

  it("handles unavailable or blocked IndexedDB errors and quota exhaustion gracefully", async () => {
    vi.stubGlobal("indexedDB", undefined);
    await storageStore.initStorage();

    expect(storageStore.state.initialized).toBe(true);
    expect(storageStore.isConnected.value).toBe(false);
    expect(storageStore.state.lastError).toContain("unavailable");

    // QuotaExceededError and SecurityError format cleanly
    expect(formatIdbError({ name: "QuotaExceededError" })).toContain("quota exceeded");
    expect(formatIdbError({ name: "SecurityError" })).toContain("unavailable or blocked");

    // Failing IndexedDB open during virtual driver write surfaces formatted message
    vi.stubGlobal("indexedDB", {
      open: () => {
        const req = { error: { name: "SecurityError" }, onerror: null, onsuccess: null };
        queueMicrotask(() => req.onerror?.());
        return req;
      },
    });
    const driver = createVirtualTreeDriver({ mode: "idb", persistIdb: true });
    await expect(driver.ensureDir(["Accounts"])).rejects.toThrow("unavailable or blocked");
  });

  it("persists User A & User B data independently inside IndexedDB across logout, refresh, and login", async () => {
    const fakeIdb = createMockIndexedDb();
    vi.stubGlobal("indexedDB", fakeIdb);

    await storageStore.initStorage();

    // User A registers on shared browser IndexedDB, creates campaign & preferences
    const regA = await registerLocalAccount({
      full_name: "Alice IDB",
      email: "alice.idb@local.test",
      password: "PasswordA123",
    });
    authStore.setSession(regA);

    await saveSettings({
      preferences: { currency: "USD", compact_numbers: true, default_date_range: "7d" },
    });
    const campA = await createCampaign({
      name: "Alice IDB Search",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "4000.00",
      daily_budget: "200.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(campA.id, {
      recorded_date: "2026-12-08",
      impressions: 5000,
      clicks: 250,
      conversions: 25,
      spend: "350.00",
      revenue: "1400.00",
    });

    // Simulate browser refresh while User A is signed in (active driver rehydrated from fakeIdb)
    setStorageDriverOverride(null);
    storageStore.state.initialized = false;
    await storageStore.initStorage();
    expect((await listCampaigns()).items).toHaveLength(1);
    expect((await fetchSettings()).preferences.currency).toBe("USD");

    // Backup export before logout
    const backupA = await downloadAccountBackup("SafeBackup123");
    expect(backupA.summary.campaign_count).toBe(1);

    // User A logs out -> sensitive state cleared
    await logoutUser();
    expect(authStore.isAuthenticated.value).toBe(false);
    expect(storageStore.state.unlocked).toBe(false);
    expect(storageStore.state.activeAccountId).toBe("");

    // User B registers on the same browser IndexedDB -> completely isolated
    const regB = await registerLocalAccount({
      full_name: "Bob IDB",
      email: "bob.idb@local.test",
      password: "PasswordB456",
    });
    authStore.setSession(regB);
    expect(regB.user.account_id).not.toBe(regA.user.account_id);
    expect((await listCampaigns()).items).toHaveLength(0);

    await createCampaign({
      name: "Bob Private Video",
      platform_id: 2,
      objective: "awareness",
      status: "active",
      total_budget: "1500.00",
      daily_budget: "75.00",
      start_date: "2026-12-01",
      end_date: "2026-12-20",
    });

    await logoutUser();

    // Simulate full browser close & reopen (clear sessionStorage, fresh initStorage) then login User A again
    sessionStorage.clear();
    storageStore.clearActiveSessionKey();
    storageStore.state.initialized = false;
    await storageStore.initStorage();

    await expect(
      loginLocalAccount({ email: "alice.idb@local.test", password: "WrongPassword1" })
    ).rejects.toThrow("Invalid email or password.");

    const loginA = await loginLocalAccount({
      email: "alice.idb@local.test",
      password: "PasswordA123",
    });
    authStore.setSession(loginA);

    const campaignsA = await listCampaigns();
    expect(campaignsA.items).toHaveLength(1);
    expect(campaignsA.items[0].name).toBe("Alice IDB Search");
    expect((await fetchAnalyticsOverview()).total_spend).toBe("350.00");

    // Validate & verify backup restore against duplicate campaign protection
    const validated = await validateBackupText(backupA.jsonText, "SafeBackup123");
    const restoreRes = await restoreValidatedBackup(validated, { skipDuplicates: true });
    expect(restoreRes.skipped_duplicates).toBe(1);
    expect(fetch).not.toHaveBeenCalled();
  });
});

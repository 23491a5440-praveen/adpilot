import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory, createRouter } from "vue-router";

import { apiRequest } from "../src/api/client";
import {
  downloadAccountBackup,
  downloadCampaignBackup,
  restoreValidatedBackup,
  validateBackupText,
} from "../src/api/backup";
import {
  addCampaignMetric,
  createCampaign,
  deleteCampaign,
  getCampaign,
  listCampaigns,
  updateCampaign,
} from "../src/api/campaigns";
import { evaluateAlerts, fetchAlerts, markAlertRead } from "../src/api/alerts";
import { fetchAnalyticsOverview } from "../src/api/analytics";
import { fetchOptimizerRecommendations } from "../src/api/optimizer";
import { downloadReportCsv, fetchReportsSummary } from "../src/api/reports";
import LocalStorageGuard from "../src/components/local/LocalStorageGuard.vue";
import {
  createDirectoryHandleDriver,
  setStorageDriverOverride,
} from "../src/local/fsDriver";
import {
  loginLocalAccount,
  logoutLocalAccount,
  recoverLocalAccountWithKey,
  registerLocalAccount,
} from "../src/local/localRepository";
import { storageStore } from "../src/local/storageStore";
import { attachAuthGuards, routes } from "../src/router";
import { authStore } from "../src/stores/auth";
import RegisterView from "../src/views/RegisterView.vue";
import {
  createMockDirectoryHandle,
  loginTestUser,
  setupLocalTestWorkspace,
  teardownLocalTestWorkspace,
  waitForCondition,
} from "./localTestHarness";

describe("Stage 9C Local-First Storage, Encryption, Isolation & Recovery", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:mock-local"),
      revokeObjectURL: vi.fn(),
    });
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("blocks external HTTP requests and creates zero fetch calls across all local operations", async () => {
    await expect(apiRequest("/campaigns")).rejects.toThrow("disabled in AdPilot Local-First mode");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("creates safe non-email account folders, hashes passwords, encrypts files, and creates campaign folders", async () => {
    const { driver, auth } = await setupLocalTestWorkspace({
      email: "Alice.Founder@Example.com",
      fullName: "Alice Founder",
      password: "Password99",
    });

    expect(auth.user.account_id).toBe("user_account_001");
    expect(auth.recovery_key).toMatch(/^ADPILOT-/);

    // Account folders use opaque safe IDs, never unsanitized emails
    const accountDirs = await driver.listDirs(["Accounts"]);
    expect(accountDirs).toEqual(["user_account_001"]);

    // Verify account.json stores PBKDF2-SHA256 hash and NEVER plaintext password
    const rawAccount = await driver.readJsonSafe(["Accounts", "user_account_001", "account.json"]);
    expect(rawAccount.ok).toBe(true);
    expect(JSON.stringify(rawAccount.data)).not.toContain("Password99");
    expect(rawAccount.data.password_hash.algorithm).toBe("PBKDF2-SHA256");
    expect(rawAccount.data.password_hash.iterations).toBe(210000);
    expect(rawAccount.data.crypto.cipher).toBe("AES-GCM");

    // Verify profile.json & settings.json are AES-256-GCM encrypted on disk
    const rawProfile = await driver.readJsonSafe(["Accounts", "user_account_001", "profile.json"]);
    expect(rawProfile.data.format).toBe("adpilot-encrypted-v1");
    expect(JSON.stringify(rawProfile.data)).not.toContain("alice.founder@example.com");

    const created = await createCampaign({
      name: "Q4 Encrypted Local Search",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "3000.00",
      daily_budget: "150.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    expect(created.id).toBe(1);
    expect(created.campaign_folder).toBe("campaign_001");

    await addCampaignMetric(created.id, {
      recorded_date: "2026-12-05",
      impressions: 5000,
      clicks: 250,
      conversions: 25,
      spend: "2800.00",
      revenue: "9000.00",
      is_simulated: false,
    });

    // Verify all 5 required campaign files exist inside campaign_001/
    expect(await driver.fileExists(["Accounts", "user_account_001", "campaigns", "campaign_001", "campaign.json"])).toBe(true);
    expect(await driver.fileExists(["Accounts", "user_account_001", "campaigns", "campaign_001", "analytics.json"])).toBe(true);
    expect(await driver.fileExists(["Accounts", "user_account_001", "campaigns", "campaign_001", "budget.json"])).toBe(true);
    expect(await driver.fileExists(["Accounts", "user_account_001", "campaigns", "campaign_001", "alerts.json"])).toBe(true);
    expect(await driver.fileExists(["Accounts", "user_account_001", "campaigns", "campaign_001", "reports", "summary.json"])).toBe(true);

    // Campaign JSON on disk is AES-GCM encrypted
    const rawCampFile = await driver.readJsonSafe(["Accounts", "user_account_001", "campaigns", "campaign_001", "campaign.json"]);
    expect(rawCampFile.data.encrypted.format).toBe("adpilot-encrypted-v1");
    expect(JSON.stringify(rawCampFile.data)).not.toContain("Q4 Encrypted Local Search");

    // Verify analytics, optimizer, alerts, reports, and CSV export write locally
    const overview = await fetchAnalyticsOverview();
    expect(overview.total_campaigns).toBe(1);
    expect(overview.total_spend).toBe("2800.00");
    expect(overview.roas).toBe("3.21");

    const opt = await fetchOptimizerRecommendations();
    expect(opt.recommendations).toHaveLength(1);

    const alertsRes = await fetchAlerts({ evaluate: true });
    expect(alertsRes.alerts.some((a) => a.alert_type === "overspend")).toBe(true);
    await markAlertRead(alertsRes.alerts[0].id, true);

    const csv = await downloadReportCsv("campaigns");
    expect(csv.csvText).toContain("Q4 Encrypted Local Search");
    expect(await driver.fileExists(["Accounts", "user_account_001", "exports", csv.filename])).toBe(true);
    expect(fetch).not.toHaveBeenCalled();
  });

  it("enforces strict isolation between two local accounts inside the same AdPilot folder", async () => {
    const { driver } = await setupLocalTestWorkspace({
      email: "user1@local.test",
      fullName: "User One",
      password: "Password11",
    });

    await createCampaign({
      name: "Account One Secret Campaign",
      platform_id: 1,
      objective: "traffic",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "50.00",
      start_date: "2026-12-01",
      end_date: "2026-12-20",
    });

    await logoutLocalAccount();
    authStore.clearSession("");

    const user2 = await registerLocalAccount({
      full_name: "User Two",
      email: "user2@local.test",
      password: "Password22",
    });
    authStore.setSession(user2);

    expect(user2.user.account_id).toBe("user_account_002");
    expect(await driver.listDirs(["Accounts"])).toEqual(["user_account_001", "user_account_002"]);

    // Account 2 sees 0 campaigns and cannot fetch Account 1 campaign #1
    const list2 = await listCampaigns();
    expect(list2.items).toHaveLength(0);
    await expect(getCampaign(1)).rejects.toThrow("was not found");
  });

  it("supports FileSystemDirectoryHandle permission revocation, reconnect, refresh persistence, and browser reopen unlock", async () => {
    const mockHandle = createMockDirectoryHandle("Documents");
    const fsDriver = createDirectoryHandleDriver(mockHandle, {
      mode: "fs_access",
      folderName: "Documents",
    });
    setStorageDriverOverride(fsDriver);
    await storageStore.initStorage();

    const auth = await registerLocalAccount({
      full_name: "Maya Patel",
      email: "maya@local.test",
      password: "StrongPass99",
    });
    authStore.setSession(auth);

    await createCampaign({
      name: "Reopen Persistent Campaign",
      platform_id: 2,
      objective: "awareness",
      status: "active",
      total_budget: "2200.00",
      daily_budget: "110.00",
      start_date: "2026-12-01",
      end_date: "2026-12-25",
    });

    // Simulate page refresh: clear in-memory auth state, sync from localStorage/sessionStorage
    authStore.syncFromStorage();
    await storageStore.initStorage();
    const afterRefresh = await listCampaigns();
    expect(afterRefresh.items).toHaveLength(1);
    expect(afterRefresh.items[0].name).toBe("Reopen Persistent Campaign");

    // Simulate closing and reopening browser (sessionStorage DEK wiped, permission reverted to prompt)
    sessionStorage.clear();
    storageStore.clearActiveSessionKey();
    mockHandle.__setPermission("prompt");

    await expect(listCampaigns()).rejects.toThrow(/Folder access|permission|lock/i);

    // Grant permission & unlock with password
    mockHandle.__setPermission("granted");
    const router = attachAuthGuards(createRouter({ history: createMemoryHistory(), routes }));
    const guard = mount(LocalStorageGuard, { global: { plugins: [router] } });

    await guard.find("input[type='password']").setValue("StrongPass99");
    await guard.find("form.unlock-form").trigger("submit.prevent");
    await waitForCondition(() => storageStore.state.unlocked);

    const afterReopen = await listCampaigns();
    expect(afterReopen.items).toHaveLength(1);
    expect(afterReopen.items[0].name).toBe("Reopen Persistent Campaign");
  });

  it("handles permission denial cleanly on RegisterView and supports privacy disclosure", async () => {
    setStorageDriverOverride(null);
    vi.stubGlobal("window", Object.assign(window, {
      showDirectoryPicker: vi.fn().mockRejectedValue(
        Object.assign(new Error("User cancelled"), { name: "AbortError" })
      ),
    }));

    const router = attachAuthGuards(createRouter({ history: createMemoryHistory(), routes }));
    await router.push("/register");
    await router.isReady();

    const wrapper = mount(RegisterView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.text()).toContain("stored locally on your device");
    expect(wrapper.text()).toContain("Keep a backup of this folder");

    await wrapper.find("button").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Folder selection was cancelled");
  });

  it("rejects wrong passwords and recovers encrypted data locally via Local Recovery Key", async () => {
    const { auth } = await setupLocalTestWorkspace({
      email: "recover@local.test",
      fullName: "Recover User",
      password: "OldPassword1",
    });

    const created = await createCampaign({
      name: "Campaign Before Reset",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "4000.00",
      daily_budget: "200.00",
      start_date: "2026-12-01",
      end_date: "2026-12-30",
    });

    await logoutLocalAccount();
    authStore.clearSession("");

    await expect(
      loginLocalAccount({ email: "recover@local.test", password: "WrongPassword9" })
    ).rejects.toThrow("Invalid email or password.");

    await recoverLocalAccountWithKey({
      email: "recover@local.test",
      recovery_key: auth.recovery_key,
      new_password: "NewPassword2",
    });

    const relogin = await loginTestUser({
      email: "recover@local.test",
      password: "NewPassword2",
    });
    expect(relogin.user.email).toBe("recover@local.test");

    const campaignsAfter = await listCampaigns();
    expect(campaignsAfter.items).toHaveLength(1);
    expect(campaignsAfter.items[0].id).toBe(created.id);
    expect(campaignsAfter.items[0].name).toBe("Campaign Before Reset");
  });

  it("handles missing/corrupted JSON files gracefully without silently overwriting or crashing", async () => {
    const { driver } = await setupLocalTestWorkspace({
      email: "corrupt@local.test",
      fullName: "Corrupt Tester",
      password: "SafePass123",
    });

    const c = await createCampaign({
      name: "Healthy Campaign",
      platform_id: 1,
      objective: "traffic",
      status: "draft",
      total_budget: "1500.00",
      daily_budget: "75.00",
      start_date: "2026-12-01",
      end_date: "2026-12-15",
    });

    // Corrupt analytics.json & delete registry.json on disk
    await driver.writeTextFile(
      ["Accounts", "user_account_001", "campaigns", "campaign_001", "analytics.json"],
      "{not-valid-json!!!"
    );
    await driver.writeTextFile(["registry.json"], "{corrupted-registry");

    // Campaign listing & deletion still work, and warning is recorded cleanly
    const listed = await listCampaigns();
    expect(listed.items).toHaveLength(1);
    expect(storageStore.state.corruptionWarnings.length).toBeGreaterThan(0);

    // Update & edit then delete cleanly
    const updated = await updateCampaign(c.id, { status: "active" });
    expect(updated.status).toBe("active");

    await deleteCampaign(c.id);
    expect((await listCampaigns()).items).toHaveLength(0);
    expect(await driver.dirExists(["Accounts", "user_account_001", "campaigns", "campaign_001"])).toBe(false);
  });

  it("exports account & campaign backups, rejects tampered files, and restores safely without clobbering existing data", async () => {
    await setupLocalTestWorkspace({
      email: "backup@local.test",
      fullName: "Backup Owner",
      password: "BackupPass123",
    });

    const camp = await createCampaign({
      name: "Backed Up Campaign",
      platform_id: 3,
      objective: "awareness",
      status: "active",
      total_budget: "5000.00",
      daily_budget: "250.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });
    await addCampaignMetric(camp.id, {
      recorded_date: "2026-12-04",
      impressions: 3000,
      clicks: 90,
      conversions: 9,
      spend: "300.00",
      revenue: "1200.00",
    });
    await evaluateAlerts();

    const accountBackup = await downloadAccountBackup("BackupPass99");
    expect(accountBackup.summary.campaign_count).toBe(1);
    expect(accountBackup.encrypted).toBe(true);
    expect(accountBackup.jsonText).not.toContain("Backed Up Campaign");

    const campBackup = await downloadCampaignBackup(camp.id, "BackupPass99");
    expect(campBackup.filename).toContain("campaign_001");
    expect(campBackup.encrypted).toBe(true);

    // Wrong backup password or tampered ciphertext is rejected cleanly
    await expect(validateBackupText(accountBackup.jsonText, "WrongBackupPw1")).rejects.toThrow(
      "Incorrect backup password"
    );

    const tamperedObj = JSON.parse(accountBackup.jsonText);
    tamperedObj.ciphertext = "AAAA" + tamperedObj.ciphertext.slice(4);
    await expect(
      validateBackupText(JSON.stringify(tamperedObj), "BackupPass99")
    ).rejects.toThrow("Incorrect backup password or corrupted");

    // Restoring duplicate is skipped safely
    const valid = await validateBackupText(accountBackup.jsonText, "BackupPass99");
    const dupRestore = await restoreValidatedBackup(valid, { skipDuplicates: true });
    expect(dupRestore.skipped_duplicates).toBe(1);
    expect(dupRestore.imported_campaigns).toBe(0);

    // Delete original then restore cleanly
    await deleteCampaign(camp.id);
    expect((await listCampaigns()).items).toHaveLength(0);

    const fullRestore = await restoreValidatedBackup(valid, { restoreSettings: true });
    expect(fullRestore.imported_campaigns).toBe(1);
    expect(fullRestore.settings_restored).toBe(true);

    const after = await listCampaigns();
    expect(after.items).toHaveLength(1);
    expect(after.items[0].name).toBe("Backed Up Campaign");
  });
});

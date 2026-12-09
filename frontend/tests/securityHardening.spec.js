import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

const NativeURL = globalThis.URL;
import { mount } from "@vue/test-utils";

import {
  downloadAccountBackup,
  inspectBackupHeader,
  restoreValidatedBackup,
  validateBackupText,
} from "../src/api/backup";
import { logoutUser } from "../src/api/auth";
import { createCampaign, listCampaigns } from "../src/api/campaigns";
import {
  createProvisionedWorkspaceKeys,
  encryptJson,
  hashPassword,
  sha256Hex,
} from "../src/local/crypto";
import {
  loginLocalAccount,
  registerLocalAccount,
} from "../src/local/localRepository";
import { storageStore } from "../src/local/storageStore";
import { authStore } from "../src/stores/auth";
import SettingsView from "../src/views/SettingsView.vue";
import {
  loginTestUser,
  setupLocalTestWorkspace,
  teardownLocalTestWorkspace,
  waitForCondition,
} from "./localTestHarness";

describe("Stage 9E Security Hardening", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn(() => "blob:mock-9e"),
      revokeObjectURL: vi.fn(),
    });
  });

  afterEach(() => {
    teardownLocalTestWorkspace();
    vi.unstubAllGlobals();
  });

  it("encrypts account & campaign backups with PBKDF2 + AES-256-GCM, rejects weak/wrong passwords, and supports legacy plaintext import", async () => {
    await setupLocalTestWorkspace({
      email: "hardened@local.test",
      fullName: "Hardened Owner",
      password: "OwnerPassword1",
    });

    await createCampaign({
      name: "Confidential Launch Campaign",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "4200.00",
      daily_budget: "210.00",
      start_date: "2026-12-01",
      end_date: "2026-12-31",
    });

    // Reject weak backup passwords
    await expect(downloadAccountBackup("short")).rejects.toThrow("at least 8 characters");

    // Two consecutive exports use unique random salts and IVs
    const exp1 = await downloadAccountBackup("BackupSecret#99");
    const exp2 = await downloadAccountBackup("BackupSecret#99");

    const parsed1 = JSON.parse(exp1.jsonText);
    const parsed2 = JSON.parse(exp2.jsonText);
    expect(parsed1.format).toBe("adpilot-encrypted-backup-v1");
    expect(parsed1.kdf.algorithm).toBe("PBKDF2-SHA256");
    expect(parsed1.kdf.iterations).toBe(210000);
    expect(parsed1.cipher.algorithm).toBe("AES-GCM");
    expect(parsed1.cipher.key_bits).toBe(256);
    expect(parsed1.kdf.salt).not.toBe(parsed2.kdf.salt);
    expect(parsed1.cipher.iv).not.toBe(parsed2.cipher.iv);

    // Zero plaintext confidential data in encrypted export
    expect(exp1.jsonText).not.toContain("Confidential Launch Campaign");
    expect(exp1.jsonText).not.toContain("hardened@local.test");
    expect(exp1.jsonText).not.toContain("BackupSecret#99");

    // Header inspection identifies encrypted vs legacy plaintext
    const header = inspectBackupHeader(exp1.jsonText);
    expect(header.encrypted).toBe(true);
    expect(header.campaign_count).toBe(1);

    // Wrong decryption password fails cleanly
    await expect(validateBackupText(exp1.jsonText, "WrongBackupPassword1")).rejects.toThrow(
      "Incorrect backup password"
    );

    // Correct decryption password succeeds
    const validated = await validateBackupText(exp1.jsonText, "BackupSecret#99");
    expect(validated.encrypted).toBe(true);
    expect(validated.campaign_count).toBe(1);

    // Legacy Stage 9C plaintext backup remains importable with warning flag
    const legacyData = {
      source_account_id: "legacy_account_001",
      campaigns: [
        {
          campaign: {
            id: 99,
            name: "Legacy Stage 9C Campaign",
            platform_id: 2,
            objective: "traffic",
            status: "draft",
            total_budget: "1200.00",
            daily_budget: "60.00",
            start_date: "2026-12-01",
            end_date: "2026-12-20",
          },
          metrics: [],
          alerts: [],
        },
      ],
    };
    const legacyJson = JSON.stringify({
      format: "adpilot-campaign-backup-v1",
      exported_at: "2026-12-06T12:00:00Z",
      checksum_sha256: await sha256Hex(JSON.stringify(legacyData)),
      data: legacyData,
    });
    const legacyHeader = inspectBackupHeader(legacyJson);
    expect(legacyHeader.legacy_plaintext).toBe(true);
    const validatedLegacy = await validateBackupText(legacyJson);
    expect(validatedLegacy.legacy_plaintext).toBe(true);
    const restoredLegacy = await restoreValidatedBackup(validatedLegacy);
    expect(restoredLegacy.imported_campaigns).toBe(1);

    const all = await listCampaigns();
    expect(all.items.map((c) => c.name)).toContain("Legacy Stage 9C Campaign");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("keeps active workspace DEK non-extractable, omits raw keys from Web Storage, and scrubs state on logout/switch", async () => {
    await setupLocalTestWorkspace({
      email: "keyguard@local.test",
      fullName: "Key Guard",
      password: "Password99",
    });

    const activeKey = await storageStore.getActiveSessionKey("user_account_001");
    expect(activeKey).toBeTruthy();
    expect(activeKey.extractable).toBe(false);
    await expect(globalThis.crypto.subtle.exportKey("raw", activeKey)).rejects.toThrow();

    // Verify neither sessionStorage nor localStorage stores any raw DEK key string
    expect(sessionStorage.getItem("adpilot_session_dek_b64")).toBeNull();
    expect(localStorage.getItem("adpilot_session_dek_b64")).toBeNull();

    await createCampaign({
      name: "Account One Only Campaign",
      platform_id: 1,
      objective: "awareness",
      status: "active",
      total_budget: "1000.00",
      daily_budget: "50.00",
      start_date: "2026-12-01",
      end_date: "2026-12-15",
    });

    // Account switching clears previous account state cleanly
    await logoutUser();
    expect(authStore.isAuthenticated.value).toBe(false);
    expect(storageStore.state.unlocked).toBe(false);
    expect(await storageStore.getActiveSessionKey("user_account_001")).toBeNull();

    const user2 = await registerLocalAccount({
      full_name: "Second Account",
      email: "second@local.test",
      password: "Password88",
    });
    authStore.setSession(user2);

    const key2 = await storageStore.getActiveSessionKey("user_account_002");
    expect(key2.extractable).toBe(false);
    expect((await listCampaigns()).items).toHaveLength(0);
  });

  it("uses per-workspace salted lookup digests and non-destructively upgrades legacy unsalted Stage 9C accounts on login", async () => {
    const { driver } = await setupLocalTestWorkspace({
      email: "v2user@local.test",
      fullName: "V2 User",
      password: "Password123",
    });

    // workspace.json created with random lookup_salt; registry/account omit bare unsalted email_hash
    const wsRes = await driver.readJsonSafe(["workspace.json"]);
    expect(wsRes.ok).toBe(true);
    expect(typeof wsRes.data.lookup_salt).toBe("string");

    const v2Account = await driver.readJsonSafe(["Accounts", "user_account_001", "account.json"]);
    expect(v2Account.data.lookup_version).toBe(2);
    expect(v2Account.data.lookup_digest).toBeTruthy();
    expect(v2Account.data.email_hash).toBeUndefined();

    const unsalted = await sha256Hex("v2user@local.test");
    const reg = await driver.readJsonSafe(["registry.json"]);
    expect(JSON.stringify(reg.data)).not.toContain(unsalted);

    // Seed a legacy Stage 9C account (version 1 with email_hash only) directly on disk
    const legacyEmail = "legacy.stage9c@local.test";
    const legacyPass = "LegacyPass123";
    const legacyRecKey = "ADPILOT-LEG9-C001-TEST-ABCD";
    const provisioned = await createProvisionedWorkspaceKeys(legacyPass, legacyRecKey);
    const legacyAccountObj = {
      version: 1,
      user_id: 2,
      account_id: "user_account_002",
      email_hash: await sha256Hex(legacyEmail),
      password_hash: await hashPassword(legacyPass),
      recovery_hash: await hashPassword(legacyRecKey),
      crypto: {
        cipher: "AES-GCM",
        key_bits: 256,
        wrapped_dek_password: provisioned.wrappedByPassword,
        wrapped_dek_recovery: provisioned.wrappedByRecovery,
      },
      is_active: true,
      created_at: "2026-12-06T10:00:00Z",
      updated_at: "2026-12-06T10:00:00Z",
    };
    await driver.ensureDir(["Accounts", "user_account_002", "campaigns"]);
    await driver.writeJsonSafe(["Accounts", "user_account_002", "account.json"], legacyAccountObj);
    await driver.writeJsonSafe(
      ["Accounts", "user_account_002", "profile.json"],
      await encryptJson(provisioned.runtimeKey, {
        id: 2,
        account_id: "user_account_002",
        full_name: "Legacy Owner",
        email: legacyEmail,
        is_active: true,
        created_at: "2026-12-06T10:00:00Z",
      })
    );

    await logoutUser();

    // Logging in succeeds and upgrades account.json + registry.json non-destructively to v2
    const authRes = await loginLocalAccount({ email: legacyEmail, password: legacyPass });
    expect(authRes.user.account_id).toBe("user_account_002");

    const upgradedAcc = await driver.readJsonSafe(["Accounts", "user_account_002", "account.json"]);
    expect(upgradedAcc.data.lookup_version).toBe(2);
    expect(upgradedAcc.data.lookup_digest).toBeTruthy();
    expect(upgradedAcc.data.email_hash).toBeUndefined();
  });

  it("validates SettingsView encrypted backup export & decryption UI flow end to end", async () => {
    await setupLocalTestWorkspace();
    await createCampaign({
      name: "Settings UI Backup Campaign",
      platform_id: 1,
      objective: "conversions",
      status: "active",
      total_budget: "2500.00",
      daily_budget: "125.00",
      start_date: "2026-12-01",
      end_date: "2026-12-28",
    });

    const wrapper = mount(SettingsView);
    await waitForCondition(() => wrapper.text().includes("Encrypted Backup & Restore"));

    await wrapper.find('input[aria-label="Backup encryption password"]').setValue("123");
    await wrapper.find(".backup-export-row button.btn-primary").trigger("click");
    expect(wrapper.text()).toContain("at least 8 characters");

    await wrapper.find('input[aria-label="Backup encryption password"]').setValue("StrongBackup99");
    await wrapper.find(".backup-export-row button.btn-primary").trigger("click");
    await waitForCondition(() => wrapper.text().includes("Exported AES-256-GCM encrypted backup"));

    expect(wrapper.text()).toContain("Exported AES-256-GCM encrypted backup");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("enforces app-shell-only offline caching in public/sw.js and blocks caching user/campaign files", async () => {
    const swPath = path.resolve(import.meta.dirname, "../public/sw.js");
    const swSource = fs.readFileSync(swPath, "utf8");

    const listeners = {};
    const store = new Map();
    const deletedCaches = [];

    const mockCache = {
      async addAll(urls) {
        for (const u of urls) store.set(u, { url: u, status: 200 });
      },
      async put(req, res) {
        const key = typeof req === "string" ? req : req.url;
        store.set(key, res);
      },
      async match(req) {
        const key = typeof req === "string" ? req : req.url;
        return store.get(key) || undefined;
      },
    };

    const sandbox = {
      URL: NativeURL,
      Response: class MockResponse {
        constructor(body, init = {}) {
          this.body = body;
          this.status = init.status || 200;
          this.ok = this.status >= 200 && this.status < 300;
          this.type = "basic";
        }
        clone() {
          return this;
        }
      },
      caches: {
        async open() {
          return mockCache;
        },
        async keys() {
          return ["adpilot-shell-v0", "adpilot-shell-v1"];
        },
        async delete(name) {
          deletedCaches.push(name);
          return true;
        },
        async match(req) {
          return mockCache.match(req);
        },
      },
      fetch: vi.fn(async (req) => {
        if (req.url.includes("offline-fail")) throw new Error("Network down");
        return {
          ok: true,
          status: 200,
          type: "basic",
          url: req.url,
          clone() {
            return this;
          },
        };
      }),
      self: {
        location: { origin: "https://adpilot.pages.dev", href: "https://adpilot.pages.dev/" },
        skipWaiting: vi.fn().mockResolvedValue(undefined),
        clients: { claim: vi.fn().mockResolvedValue(undefined) },
        addEventListener(type, fn) {
          listeners[type] = fn;
        },
      },
    };

    vm.runInNewContext(swSource, sandbox);

    // 1. Install caches shell only
    let installPromise;
    listeners.install({ waitUntil: (p) => (installPromise = p) });
    await installPromise;
    expect(store.has("./index.html")).toBe(true);
    expect(store.has("./favicon.svg")).toBe(true);

    // 2. Activate removes old shell cache only without touching local user storage
    let activatePromise;
    listeners.activate({ waitUntil: (p) => (activatePromise = p) });
    await activatePromise;
    expect(deletedCaches).toEqual(["adpilot-shell-v0"]);

    // 3. Sensitive URLs & non-GET & cross-origin are NEVER intercepted or cached
    for (const sensitiveUrl of [
      "https://adpilot.pages.dev/api/v1/campaigns",
      "https://adpilot.pages.dev/Accounts/user_account_001/account.json",
      "https://adpilot.pages.dev/backup.adpilot.json",
      "https://evil.example/assets/app.js",
    ]) {
      const respondSpy = vi.fn();
      listeners.fetch({
        request: { method: "GET", url: sensitiveUrl, mode: "cors", destination: "" },
        respondWith: respondSpy,
      });
      expect(respondSpy).not.toHaveBeenCalled();
    }

    // 4. Positive static asset request is cached and served cleanly
    let assetPromise;
    listeners.fetch({
      request: {
        method: "GET",
        url: "https://adpilot.pages.dev/assets/index-test.js",
        mode: "cors",
        destination: "script",
      },
      respondWith: (p) => (assetPromise = p),
    });
    const assetRes = await assetPromise;
    expect(assetRes.status).toBe(200);
    expect(store.has("https://adpilot.pages.dev/assets/index-test.js")).toBe(true);

    // 5. Cached navigation falls back to ./index.html when offline
    let navRespPromise;
    listeners.fetch({
      request: {
        method: "GET",
        url: "https://adpilot.pages.dev/offline-fail",
        mode: "navigate",
        destination: "document",
      },
      respondWith: (p) => (navRespPromise = p),
    });
    const offlineShell = await navRespPromise;
    expect(offlineShell).toEqual({ url: "./index.html", status: 200 });
  });
});

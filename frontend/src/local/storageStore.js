/**
 * Reactive store coordinating local-first folder selection, browser permissions,
 * OPFS/IndexedDB fallback, non-extractable active encryption keys, and corruption warnings.
 *
 * Security hardening (Stage 9E):
 * - Active DEK is always held as a non-extractable CryptoKey (extractable: false).
 * - Zero raw DEK bytes are ever written to sessionStorage or localStorage.
 * - Cross-refresh persistence pairs a random per-tab nonce in sessionStorage with a
 *   structured-cloned non-extractable CryptoKey in IndexedDB; closing the tab/browser
 *   invalidates the nonce and triggers automatic cleanup of the IndexedDB vault entry.
 */

import { computed, reactive } from "vue";
import {
  generateRandomBase64,
  isWebCryptoSupported,
  sha256Hex,
  toNonExtractableKey,
} from "./crypto";
import {
  clearPersistedDirectoryHandle,
  createDirectoryHandleDriver,
  createVirtualTreeDriver,
  getStorageDriverOverride,
  loadPersistedDirectoryHandle,
  queryHandlePermission,
  requestHandlePermission,
  savePersistedDirectoryHandle,
  supportsFileSystemAccess,
  supportsIndexedDb,
  supportsOpfs,
} from "./fsDriver";

const FALLBACK_MODE_KEY = "adpilot_local_fallback_mode";
const SESSION_NONCE_KEY = "adpilot_session_vault_nonce";
const SESSION_ACCOUNT_KEY = "adpilot_session_account_id";

const VAULT_DB_NAME = "adpilot_session_vault_db";
const VAULT_STORE = "vault";
const VAULT_RECORD_KEY = "active_workspace_key";

let activeDriverRef = null;
let savedDirectoryHandleRef = null;
let activeDekKeyRef = null;

function safeLocalGet(key) {
  try {
    return typeof localStorage !== "undefined" ? localStorage.getItem(key) : null;
  } catch {
    return null;
  }
}

function safeLocalSet(key, val) {
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(key, val);
    }
  } catch {
    // Ignore storage restriction errors
  }
}

function safeLocalRemove(key) {
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore
  }
}

function safeSessionGet(key) {
  try {
    return typeof sessionStorage !== "undefined" ? sessionStorage.getItem(key) : null;
  } catch {
    return null;
  }
}

function safeSessionSet(key, val) {
  try {
    if (typeof sessionStorage !== "undefined") {
      sessionStorage.setItem(key, val);
    }
  } catch {
    // Ignore
  }
}

function safeSessionRemove(key) {
  try {
    if (typeof sessionStorage !== "undefined") {
      sessionStorage.removeItem(key);
    }
  } catch {
    // Ignore
  }
}

function openVaultIdb() {
  return new Promise((resolve, reject) => {
    if (!supportsIndexedDb()) {
      reject(new Error("IndexedDB unavailable."));
      return;
    }
    const req = indexedDB.open(VAULT_DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(VAULT_STORE)) {
        db.createObjectStore(VAULT_STORE);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error || new Error("Failed to open session vault IDB."));
  });
}

async function saveVaultRecord(record) {
  if (!supportsIndexedDb()) return false;
  try {
    const db = await openVaultIdb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(VAULT_STORE, "readwrite");
      tx.objectStore(VAULT_STORE).put(record, VAULT_RECORD_KEY);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
    return true;
  } catch {
    return false;
  }
}

async function loadVaultRecord() {
  if (!supportsIndexedDb()) return null;
  try {
    const db = await openVaultIdb();
    const record = await new Promise((resolve, reject) => {
      const tx = db.transaction(VAULT_STORE, "readonly");
      const req = tx.objectStore(VAULT_STORE).get(VAULT_RECORD_KEY);
      req.onsuccess = () => resolve(req.result || null);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return record;
  } catch {
    return null;
  }
}

async function deleteVaultRecord() {
  if (!supportsIndexedDb()) return;
  try {
    const db = await openVaultIdb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(VAULT_STORE, "readwrite");
      tx.objectStore(VAULT_STORE).delete(VAULT_RECORD_KEY);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Non-fatal cleanup
  }
}

const state = reactive({
  initialized: false,
  mode: "unselected", // "fs_access" | "opfs" | "idb" | "memory" | "unselected"
  folderName: "",
  permissionState: "needs_selection", // "granted" | "prompt" | "denied" | "needs_selection"
  hasSavedHandle: false,
  isLaptopFolder: false,
  activeAccountId: safeSessionGet(SESSION_ACCOUNT_KEY) || "",
  unlocked: false,
  lastError: "",
  corruptionWarnings: [],
  pendingRecoveryKey: "",
  pendingRecoveryAccountId: "",
});

export const storageStore = {
  state,

  fsSupported: computed(() => supportsFileSystemAccess()),
  opfsSupported: computed(() => supportsOpfs()),
  idbSupported: computed(() => supportsIndexedDb()),
  cryptoSupported: computed(() => isWebCryptoSupported()),

  isConnected: computed(
    () => state.permissionState === "granted" && activeDriverRef !== null
  ),

  needsReconnect: computed(
    () =>
      state.mode === "fs_access" &&
      state.hasSavedHandle &&
      (state.permissionState === "prompt" || state.permissionState === "denied")
  ),

  isFallbackMode: computed(() => state.mode === "opfs"),

  isIndexedDbPrimary: computed(() => state.mode === "idb"),

  storageModeLabel: computed(() => {
    if (state.mode === "fs_access") {
      return "Laptop Folder (File System Access API)";
    }
    if (state.mode === "idb") {
      return "Browser IndexedDB Storage (Local Device)";
    }
    if (state.mode === "opfs") {
      return "Browser Private Storage (OPFS Fallback)";
    }
    if (state.mode === "memory") {
      return "Local Test Folder Driver";
    }
    return "No Local Storage Selected";
  }),

  getDriver() {
    const override = getStorageDriverOverride();
    if (override) {
      activeDriverRef = override;
      return override;
    }
    return activeDriverRef;
  },

  async setActiveSessionKey(dekKey, accountId) {
    // Ensure stored runtime key is ALWAYS non-extractable (extractable: false)
    const hardenedKey = dekKey ? await toNonExtractableKey(dekKey) : null;
    activeDekKeyRef = hardenedKey;
    state.activeAccountId = accountId || "";
    state.unlocked = Boolean(hardenedKey);

    if (hardenedKey && accountId) {
      safeSessionSet(SESSION_ACCOUNT_KEY, accountId);
      try {
        // Bind a non-extractable CryptoKey in IndexedDB to an ephemeral session nonce in sessionStorage
        const nonce = generateRandomBase64(32);
        const nonceHash = await sha256Hex(nonce);
        const stored = await saveVaultRecord({
          accountId,
          nonceHash,
          dekKey: hardenedKey,
        });
        if (stored) {
          safeSessionSet(SESSION_NONCE_KEY, nonce);
        } else {
          safeSessionRemove(SESSION_NONCE_KEY);
        }
      } catch {
        safeSessionRemove(SESSION_NONCE_KEY);
      }
    } else {
      safeSessionRemove(SESSION_NONCE_KEY);
      safeSessionRemove(SESSION_ACCOUNT_KEY);
      await deleteVaultRecord();
    }
  },

  async getActiveSessionKey(expectedAccountId = "") {
    if (activeDekKeyRef && (!expectedAccountId || state.activeAccountId === expectedAccountId)) {
      return activeDekKeyRef;
    }

    const nonce = safeSessionGet(SESSION_NONCE_KEY);
    const storedAccount = safeSessionGet(SESSION_ACCOUNT_KEY);
    if (!nonce || (expectedAccountId && storedAccount !== expectedAccountId)) {
      // Browser session closed or switched account -> scrub any stale IndexedDB vault entry
      await deleteVaultRecord();
      return null;
    }

    const record = await loadVaultRecord();
    if (!record || !record.dekKey || !record.nonceHash) {
      safeSessionRemove(SESSION_NONCE_KEY);
      return null;
    }

    const candidateHash = await sha256Hex(nonce);
    if (
      candidateHash !== record.nonceHash ||
      (expectedAccountId && record.accountId !== expectedAccountId)
    ) {
      safeSessionRemove(SESSION_NONCE_KEY);
      await deleteVaultRecord();
      return null;
    }

    activeDekKeyRef = record.dekKey;
    state.activeAccountId = record.accountId || expectedAccountId;
    state.unlocked = true;
    return activeDekKeyRef;
  },

  clearActiveSessionKey() {
    activeDekKeyRef = null;
    state.unlocked = false;
    state.activeAccountId = "";
    state.pendingRecoveryKey = "";
    state.pendingRecoveryAccountId = "";
    safeSessionRemove(SESSION_NONCE_KEY);
    safeSessionRemove(SESSION_ACCOUNT_KEY);
    deleteVaultRecord().catch(() => {});
  },

  setPendingRecoveryKey(key, accountId = "") {
    state.pendingRecoveryKey = key || "";
    state.pendingRecoveryAccountId = accountId || "";
  },

  clearPendingRecoveryKey() {
    state.pendingRecoveryKey = "";
    state.pendingRecoveryAccountId = "";
  },

  addCorruptionWarning(message) {
    if (message && !state.corruptionWarnings.includes(message)) {
      state.corruptionWarnings.push(message);
    }
  },

  clearCorruptionWarnings() {
    state.corruptionWarnings = [];
  },

  async initStorage() {
    state.lastError = "";
    const override = getStorageDriverOverride();
    if (override) {
      activeDriverRef = override;
      state.mode = override.mode || "memory";
      state.folderName = override.folderName || "AdPilot";
      state.permissionState = "granted";
      state.hasSavedHandle = true;
      state.isLaptopFolder = Boolean(override.isLaptopFolder);
      state.initialized = true;
      await this.getActiveSessionKey();
      return activeDriverRef;
    }

    await this.getActiveSessionKey();

    const savedHandle = await loadPersistedDirectoryHandle();
    if (savedHandle) {
      savedDirectoryHandleRef = savedHandle;
      state.hasSavedHandle = true;
      state.mode = "fs_access";
      state.folderName = savedHandle.name || "AdPilot";
      state.isLaptopFolder = true;
      const perm = await queryHandlePermission(savedHandle, "readwrite");
      state.permissionState = perm;
      if (perm === "granted") {
        activeDriverRef = createDirectoryHandleDriver(savedHandle, {
          mode: "fs_access",
          folderName: savedHandle.name,
        });
      } else {
        activeDriverRef = null;
      }
      state.initialized = true;
      return activeDriverRef;
    }

    const fallbackChoice = safeLocalGet(FALLBACK_MODE_KEY);
    if (fallbackChoice === "opfs" && supportsOpfs()) {
      try {
        const opfsRoot = await navigator.storage.getDirectory();
        activeDriverRef = createDirectoryHandleDriver(opfsRoot, {
          mode: "opfs",
          folderName: "Origin Private File System (Browser Fallback)",
        });
        state.mode = "opfs";
        state.folderName = "Origin Private File System";
        state.permissionState = "granted";
        state.isLaptopFolder = false;
        state.initialized = true;
        return activeDriverRef;
      } catch (err) {
        state.lastError = err?.message || "Origin Private File System storage is unavailable.";
      }
    }

    // Primary persistent storage: Browser IndexedDB (automatically enabled on startup)
    if (supportsIndexedDb()) {
      try {
        const driver = createVirtualTreeDriver({
          mode: "idb",
          persistIdb: true,
          folderName: "Browser IndexedDB Storage",
        });
        await driver.ensureDir(["Accounts"]);
        safeLocalSet(FALLBACK_MODE_KEY, "idb");
        activeDriverRef = driver;
        state.mode = "idb";
        state.folderName = "Browser IndexedDB Storage";
        state.permissionState = "granted";
        state.hasSavedHandle = false;
        state.isLaptopFolder = false;
        state.initialized = true;
        return activeDriverRef;
      } catch (err) {
        state.lastError =
          err?.message || "Browser IndexedDB storage is unavailable or blocked.";
      }
    }

    // Graceful OPFS fallback when IndexedDB is unavailable or blocked (e.g. restricted mode)
    if (supportsOpfs()) {
      try {
        const opfsRoot = await navigator.storage.getDirectory();
        const driver = createDirectoryHandleDriver(opfsRoot, {
          mode: "opfs",
          folderName: "Origin Private File System (Browser Fallback)",
        });
        await driver.ensureDir(["Accounts"]);
        safeLocalSet(FALLBACK_MODE_KEY, "opfs");
        activeDriverRef = driver;
        state.mode = "opfs";
        state.folderName = "Origin Private File System";
        state.permissionState = "granted";
        state.hasSavedHandle = false;
        state.isLaptopFolder = false;
        state.initialized = true;
        return activeDriverRef;
      } catch (err) {
        state.lastError =
          state.lastError || err?.message || "Browser fallback storage is unavailable.";
      }
    }

    activeDriverRef = null;
    state.mode = "unselected";
    state.folderName = "";
    state.permissionState = "denied";
    state.isLaptopFolder = false;
    if (!state.lastError) {
      state.lastError =
        "Browser IndexedDB and fallback storage are unavailable in this environment. Select a laptop folder or enable site storage.";
    }
    state.initialized = true;
    return activeDriverRef;
  },

  async selectLaptopFolder() {
    state.lastError = "";
    const override = getStorageDriverOverride();
    if (override) {
      activeDriverRef = override;
      state.mode = override.mode || "memory";
      state.folderName = override.folderName || "AdPilot";
      state.permissionState = "granted";
      state.hasSavedHandle = true;
      state.isLaptopFolder = Boolean(override.isLaptopFolder);
      return override;
    }

    if (!supportsFileSystemAccess()) {
      const msg =
        "This browser does not support selecting a laptop folder directly (File System Access API). Use Browser Fallback Storage instead.";
      state.lastError = msg;
      throw new Error(msg);
    }

    let picked;
    try {
      picked = await window.showDirectoryPicker({
        id: "adpilot-local-workspace",
        mode: "readwrite",
        startIn: "documents",
      });
    } catch (err) {
      if (err?.name === "AbortError") {
        state.permissionState = savedDirectoryHandleRef ? state.permissionState : "needs_selection";
        const msg = "Folder selection was cancelled. Please select a folder on your device to continue.";
        state.lastError = msg;
        throw new Error(msg);
      }
      if (err?.name === "NotAllowedError" || err?.name === "SecurityError") {
        state.permissionState = "denied";
        const msg =
          "Folder access permission was denied. Grant folder read/write access to store AdPilot data on your laptop.";
        state.lastError = msg;
        throw new Error(msg);
      }
      throw err;
    }

    let perm = await queryHandlePermission(picked, "readwrite");
    if (perm !== "granted") {
      perm = await requestHandlePermission(picked, "readwrite");
    }
    if (perm !== "granted") {
      state.permissionState = perm;
      const msg =
        "Read and write permission was not granted for the selected folder. Please retry and allow folder access.";
      state.lastError = msg;
      throw new Error(msg);
    }

    savedDirectoryHandleRef = picked;
    await savePersistedDirectoryHandle(picked);
    safeLocalRemove(FALLBACK_MODE_KEY);

    activeDriverRef = createDirectoryHandleDriver(picked, {
      mode: "fs_access",
      folderName: picked.name,
    });
    await activeDriverRef.ensureDir(["Accounts"]);

    state.mode = "fs_access";
    state.folderName = picked.name || "AdPilot";
    state.permissionState = "granted";
    state.hasSavedHandle = true;
    state.isLaptopFolder = true;
    state.initialized = true;
    return activeDriverRef;
  },

  async reconnectFolder() {
    state.lastError = "";
    const override = getStorageDriverOverride();
    if (override) {
      activeDriverRef = override;
      state.permissionState = "granted";
      return override;
    }

    if (savedDirectoryHandleRef) {
      const perm = await requestHandlePermission(savedDirectoryHandleRef, "readwrite");
      state.permissionState = perm;
      if (perm === "granted") {
        activeDriverRef = createDirectoryHandleDriver(savedDirectoryHandleRef, {
          mode: "fs_access",
          folderName: savedDirectoryHandleRef.name,
        });
        state.mode = "fs_access";
        state.folderName = savedDirectoryHandleRef.name || "AdPilot";
        state.isLaptopFolder = true;
        return activeDriverRef;
      }
      const msg =
        "Saved folder permission was revoked or denied. Select your AdPilot folder again to reconnect.";
      state.lastError = msg;
    }

    return this.selectLaptopFolder();
  },

  async useIndexedDbStorage() {
    state.lastError = "";
    const override = getStorageDriverOverride();
    if (override) {
      activeDriverRef = override;
      state.mode = override.mode || "memory";
      state.permissionState = "granted";
      return override;
    }

    await clearPersistedDirectoryHandle();
    savedDirectoryHandleRef = null;

    if (supportsIndexedDb()) {
      try {
        const driver = createVirtualTreeDriver({
          mode: "idb",
          persistIdb: true,
          folderName: "Browser IndexedDB Storage",
        });
        await driver.ensureDir(["Accounts"]);
        safeLocalSet(FALLBACK_MODE_KEY, "idb");
        activeDriverRef = driver;
        state.mode = "idb";
        state.folderName = "Browser IndexedDB Storage";
        state.permissionState = "granted";
        state.hasSavedHandle = false;
        state.isLaptopFolder = false;
        state.initialized = true;
        return driver;
      } catch (err) {
        const msg = err?.message || "Browser IndexedDB storage is unavailable or blocked.";
        state.lastError = msg;
        throw new Error(msg);
      }
    }

    const msg = "IndexedDB is not supported in this browser environment.";
    state.lastError = msg;
    throw new Error(msg);
  },

  async useFallbackStorage() {
    state.lastError = "";
    const override = getStorageDriverOverride();
    if (override) {
      activeDriverRef = override;
      state.mode = override.mode || "memory";
      state.permissionState = "granted";
      return override;
    }

    if (supportsIndexedDb()) {
      try {
        return await this.useIndexedDbStorage();
      } catch (idbErr) {
        state.lastError = idbErr?.message || "IndexedDB unavailable.";
      }
    }

    await clearPersistedDirectoryHandle();
    savedDirectoryHandleRef = null;

    if (supportsOpfs()) {
      try {
        const opfsRoot = await navigator.storage.getDirectory();
        const driver = createDirectoryHandleDriver(opfsRoot, {
          mode: "opfs",
          folderName: "Origin Private File System (Browser Fallback)",
        });
        await driver.ensureDir(["Accounts"]);
        safeLocalSet(FALLBACK_MODE_KEY, "opfs");
        activeDriverRef = driver;
        state.mode = "opfs";
        state.folderName = "Origin Private File System";
        state.permissionState = "granted";
        state.hasSavedHandle = false;
        state.isLaptopFolder = false;
        state.initialized = true;
        return driver;
      } catch (opfsErr) {
        const msg = opfsErr?.message || "Origin Private File System storage is unavailable.";
        state.lastError = msg;
        throw new Error(msg);
      }
    }

    const msg =
      state.lastError ||
      "Neither IndexedDB, OPFS, nor File System Access API is available in this browser.";
    state.lastError = msg;
    throw new Error(msg);
  },

  async resetFolderSelection() {
    await clearPersistedDirectoryHandle();
    safeLocalRemove(FALLBACK_MODE_KEY);
    savedDirectoryHandleRef = null;
    activeDriverRef = null;
    state.mode = "unselected";
    state.folderName = "";
    state.permissionState = "needs_selection";
    state.hasSavedHandle = false;
    state.isLaptopFolder = false;
  },

  markPermissionRevoked(status = "prompt") {
    activeDriverRef = null;
    state.permissionState = status;
  },
};

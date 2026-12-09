/**
 * Local-first filesystem & fallback storage abstraction for AdPilot.
 *
 * Storage tiers:
 * 1. "fs_access": User-selected laptop folder via File System Access API
 *    (window.showDirectoryPicker). Directory handle persisted in IndexedDB.
 * 2. "opfs": Origin Private File System fallback (navigator.storage.getDirectory).
 *    Note: Browser-managed storage, not a user-selected laptop folder.
 * 3. "idb": IndexedDB virtual file tree fallback when neither File System API nor OPFS exists.
 * 4. "memory": Ephemeral in-memory tree (used in headless unit tests or custom overrides).
 */

const HANDLE_DB_NAME = "adpilot_fs_handles_db";
const HANDLE_STORE = "handles";
const HANDLE_KEY = "root_directory";

const VFS_DB_NAME = "adpilot_local_vfs_db";
const VFS_STORE = "files";

const ROOT_APP_DIR = "AdPilot";

let customDriverOverride = null;

export function supportsFileSystemAccess() {
  return typeof window !== "undefined" && typeof window.showDirectoryPicker === "function";
}

export function supportsOpfs() {
  return (
    typeof navigator !== "undefined" &&
    Boolean(navigator.storage) &&
    typeof navigator.storage.getDirectory === "function"
  );
}

export function supportsIndexedDb() {
  return typeof indexedDB !== "undefined";
}

export function formatIdbError(err, action = "access IndexedDB") {
  const name = err?.name || "";
  if (name === "QuotaExceededError") {
    return "Browser IndexedDB storage quota exceeded. Export an encrypted backup and remove unused campaigns, or connect a laptop folder.";
  }
  if (name === "SecurityError" || name === "InvalidStateError") {
    return "Browser IndexedDB storage is unavailable or blocked (for example in private browsing or restricted site-data settings).";
  }
  if (name === "AbortError") {
    return `Browser storage transaction was aborted while attempting to ${action}.`;
  }
  return err?.message || `Unable to ${action}.`;
}

function openIdb(dbName, storeName) {
  return new Promise((resolve, reject) => {
    if (!supportsIndexedDb()) {
      reject(new Error("IndexedDB is not available in this browser environment."));
      return;
    }
    let req;
    try {
      req = indexedDB.open(dbName, 1);
    } catch (err) {
      reject(new Error(formatIdbError(err, `open IndexedDB ${dbName}`)));
      return;
    }
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(storeName)) {
        db.createObjectStore(storeName);
      }
    };
    req.onblocked = () => {
      reject(
        new Error(
          `IndexedDB ${dbName} is blocked by another open AdPilot tab. Close other tabs or refresh.`
        )
      );
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(new Error(formatIdbError(req.error, `open IndexedDB ${dbName}`)));
  });
}

export async function savePersistedDirectoryHandle(dirHandle) {
  if (!supportsIndexedDb()) return;
  const db = await openIdb(HANDLE_DB_NAME, HANDLE_STORE);
  await new Promise((resolve, reject) => {
    const tx = db.transaction(HANDLE_STORE, "readwrite");
    tx.objectStore(HANDLE_STORE).put(dirHandle, HANDLE_KEY);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error || new Error("Failed to persist folder handle."));
  });
  db.close();
}

export async function loadPersistedDirectoryHandle() {
  if (!supportsIndexedDb()) return null;
  try {
    const db = await openIdb(HANDLE_DB_NAME, HANDLE_STORE);
    const result = await new Promise((resolve, reject) => {
      const tx = db.transaction(HANDLE_STORE, "readonly");
      const req = tx.objectStore(HANDLE_STORE).get(HANDLE_KEY);
      req.onsuccess = () => resolve(req.result || null);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return result;
  } catch {
    return null;
  }
}

export async function clearPersistedDirectoryHandle() {
  if (!supportsIndexedDb()) return;
  try {
    const db = await openIdb(HANDLE_DB_NAME, HANDLE_STORE);
    await new Promise((resolve, reject) => {
      const tx = db.transaction(HANDLE_STORE, "readwrite");
      tx.objectStore(HANDLE_STORE).delete(HANDLE_KEY);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch {
    // Non-fatal cleanup
  }
}

export async function queryHandlePermission(dirHandle, mode = "readwrite") {
  if (!dirHandle) return "needs_selection";
  if (typeof dirHandle.queryPermission !== "function") return "granted";
  try {
    return await dirHandle.queryPermission({ mode });
  } catch {
    return "denied";
  }
}

export async function requestHandlePermission(dirHandle, mode = "readwrite") {
  if (!dirHandle) return "needs_selection";
  if (typeof dirHandle.requestPermission !== "function") return "granted";
  try {
    return await dirHandle.requestPermission({ mode });
  } catch {
    return "denied";
  }
}

function normalizeSegments(segments) {
  if (!Array.isArray(segments)) {
    throw new Error("Path segments must be an array.");
  }
  return segments
    .map((s) => String(s).trim())
    .filter((s) => s.length > 0 && s !== "." && s !== "..");
}

function splitPath(segments) {
  const clean = normalizeSegments(segments);
  if (clean.length === 0) {
    throw new Error("File path cannot be empty.");
  }
  return {
    dirSegments: clean.slice(0, -1),
    fileName: clean[clean.length - 1],
  };
}

/**
 * Build a driver backed by any standard FileSystemDirectoryHandle (laptop folder or OPFS).
 */
export function createDirectoryHandleDriver(rootHandle, options = {}) {
  const mode = options.mode || "fs_access";
  const isLaptopFolder = mode === "fs_access";
  const folderName = options.folderName || rootHandle?.name || ROOT_APP_DIR;

  async function resolveAppRoot(create = false) {
    if (!rootHandle) {
      throw new Error("No local storage folder is currently connected.");
    }
    if (mode === "fs_access") {
      const perm = await queryHandlePermission(rootHandle, "readwrite");
      if (perm !== "granted") {
        const err = new Error(
          perm === "denied"
            ? "Folder access permission was denied or revoked. Reconnect your AdPilot folder to continue."
            : "Folder permission is required after reopening or refreshing. Click Reconnect Folder to grant read/write access."
        );
        err.code = "FOLDER_PERMISSION_REQUIRED";
        err.permissionState = perm;
        throw err;
      }
    }
    if (rootHandle.name === ROOT_APP_DIR) {
      return rootHandle;
    }
    return rootHandle.getDirectoryHandle(ROOT_APP_DIR, { create });
  }

  async function getDirHandle(dirSegments, create = false) {
    let current = await resolveAppRoot(create);
    for (const segment of normalizeSegments(dirSegments)) {
      current = await current.getDirectoryHandle(segment, { create });
    }
    return current;
  }

  async function getOptionalDirHandle(dirSegments) {
    try {
      return await getDirHandle(dirSegments, false);
    } catch (err) {
      if (err?.code === "FOLDER_PERMISSION_REQUIRED") throw err;
      return null;
    }
  }

  return {
    mode,
    isLaptopFolder,
    folderName,
    rawHandle: rootHandle,

    async ensureDir(dirSegments) {
      await getDirHandle(dirSegments, true);
    },

    async dirExists(dirSegments) {
      const handle = await getOptionalDirHandle(dirSegments);
      return Boolean(handle);
    },

    async fileExists(segments) {
      const { dirSegments, fileName } = splitPath(segments);
      const dir = await getOptionalDirHandle(dirSegments);
      if (!dir) return false;
      try {
        await dir.getFileHandle(fileName, { create: false });
        return true;
      } catch {
        return false;
      }
    },

    async listDirs(dirSegments) {
      const dir = await getOptionalDirHandle(dirSegments);
      if (!dir) return [];
      const names = [];
      for await (const [name, entry] of dir.entries()) {
        if (entry.kind === "directory") {
          names.push(name);
        }
      }
      return names.sort();
    },

    async listFiles(dirSegments) {
      const dir = await getOptionalDirHandle(dirSegments);
      if (!dir) return [];
      const names = [];
      for await (const [name, entry] of dir.entries()) {
        if (entry.kind === "file") {
          names.push(name);
        }
      }
      return names.sort();
    },

    async readTextFile(segments) {
      const { dirSegments, fileName } = splitPath(segments);
      const dir = await getOptionalDirHandle(dirSegments);
      if (!dir) return { ok: false, missing: true };
      try {
        const fileHandle = await dir.getFileHandle(fileName, { create: false });
        const file = await fileHandle.getFile();
        return { ok: true, text: await file.text() };
      } catch (err) {
        if (err?.name === "NotFoundError") {
          return { ok: false, missing: true };
        }
        return { ok: false, missing: false, error: err?.message || "Unable to read local file." };
      }
    },

    async readJsonSafe(segments) {
      const res = await this.readTextFile(segments);
      if (!res.ok) {
        return res;
      }
      try {
        const data = JSON.parse(res.text);
        return { ok: true, data };
      } catch (err) {
        return {
          ok: false,
          missing: false,
          corrupted: true,
          error: `Corrupted JSON file (${segments.join("/")}): ${err?.message || "parse failure"}`,
        };
      }
    },

    async writeTextFile(segments, text, { overwrite = true } = {}) {
      const { dirSegments, fileName } = splitPath(segments);
      const dir = await getDirHandle(dirSegments, true);
      if (!overwrite) {
        try {
          await dir.getFileHandle(fileName, { create: false });
          throw new Error(`Refusing to overwrite existing local file: ${segments.join("/")}`);
        } catch (err) {
          if (err?.name !== "NotFoundError") {
            throw err;
          }
        }
      }
      const fileHandle = await dir.getFileHandle(fileName, { create: true });
      const writable = await fileHandle.createWritable();
      await writable.write(text);
      await writable.close();
    },

    async writeJsonSafe(segments, data, { overwrite = true } = {}) {
      const serialized = JSON.stringify(data, null, 2);
      await this.writeTextFile(segments, serialized, { overwrite });
    },

    async removeDir(dirSegments) {
      const clean = normalizeSegments(dirSegments);
      if (clean.length === 0) {
        throw new Error("Refusing to remove the root AdPilot folder.");
      }
      const parent = await getOptionalDirHandle(clean.slice(0, -1));
      if (!parent) return;
      const targetName = clean[clean.length - 1];
      try {
        await parent.removeEntry(targetName, { recursive: true });
      } catch (err) {
        if (err?.name !== "NotFoundError") {
          throw err;
        }
      }
    },
  };
}

/**
 * In-memory virtual filesystem driver (implements exact File System folder/file tree).
 * Optionally persists to IndexedDB when idbMode = true.
 */
export function createVirtualTreeDriver(options = {}) {
  const mode = options.mode || "memory";
  const folderName = options.folderName || (mode === "idb" ? "Browser IndexedDB Storage" : "MemoryTestFolder");
  const useIdb = Boolean(options.persistIdb && supportsIndexedDb());

  const files = options.initialFiles ? new Map(options.initialFiles) : new Map();
  const dirs = options.initialDirs ? new Set(options.initialDirs) : new Set(["."]);

  let hydrated = !useIdb;

  async function hydrateFromIdb() {
    if (hydrated || !useIdb) return;
    let db;
    try {
      db = await openIdb(VFS_DB_NAME, VFS_STORE);
      const snapshot = await new Promise((resolve, reject) => {
        const tx = db.transaction(VFS_STORE, "readonly");
        const req = tx.objectStore(VFS_STORE).get("vfs_tree");
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () =>
          reject(new Error(formatIdbError(req.error, "read local IndexedDB storage")));
        tx.onabort = () =>
          reject(new Error(formatIdbError(tx.error, "read local IndexedDB storage")));
      });
      if (snapshot && typeof snapshot === "object") {
        if (Array.isArray(snapshot.dirs)) {
          for (const d of snapshot.dirs) dirs.add(d);
        }
        if (Array.isArray(snapshot.files)) {
          for (const [k, v] of snapshot.files) files.set(k, v);
        }
      }
      hydrated = true;
    } catch (err) {
      throw new Error(formatIdbError(err, "read local IndexedDB storage"));
    } finally {
      if (db && typeof db.close === "function") {
        db.close();
      }
    }
  }

  async function flushToIdb() {
    if (!useIdb) return;
    let db;
    try {
      db = await openIdb(VFS_DB_NAME, VFS_STORE);
      await new Promise((resolve, reject) => {
        const tx = db.transaction(VFS_STORE, "readwrite");
        tx.objectStore(VFS_STORE).put(
          {
            dirs: Array.from(dirs),
            files: Array.from(files.entries()),
          },
          "vfs_tree"
        );
        tx.oncomplete = () => resolve();
        tx.onerror = () =>
          reject(new Error(formatIdbError(tx.error, "save to local IndexedDB storage")));
        tx.onabort = () =>
          reject(new Error(formatIdbError(tx.error, "save to local IndexedDB storage")));
      });
    } catch (err) {
      throw new Error(formatIdbError(err, "save to local IndexedDB storage"));
    } finally {
      if (db && typeof db.close === "function") {
        db.close();
      }
    }
  }

  function registerDirHierarchy(segments) {
    const clean = normalizeSegments(segments);
    let prefix = "";
    dirs.add(".");
    for (const seg of clean) {
      prefix = prefix ? `${prefix}/${seg}` : seg;
      dirs.add(prefix);
    }
    return prefix || ".";
  }

  return {
    mode,
    isLaptopFolder: Boolean(options.simulateLaptopFolder),
    folderName,
    _files: files,
    _dirs: dirs,

    async ensureDir(dirSegments) {
      await hydrateFromIdb();
      registerDirHierarchy(dirSegments);
      await flushToIdb();
    },

    async dirExists(dirSegments) {
      await hydrateFromIdb();
      const key = normalizeSegments(dirSegments).join("/") || ".";
      return dirs.has(key);
    },

    async fileExists(segments) {
      await hydrateFromIdb();
      const key = normalizeSegments(segments).join("/");
      return files.has(key);
    },

    async listDirs(dirSegments) {
      await hydrateFromIdb();
      const clean = normalizeSegments(dirSegments);
      const prefix = clean.join("/");
      const result = new Set();
      for (const d of dirs) {
        if (d === ".") continue;
        if (!prefix) {
          if (!d.includes("/")) result.add(d);
        } else if (d.startsWith(`${prefix}/`)) {
          const rest = d.slice(prefix.length + 1);
          if (rest && !rest.includes("/")) {
            result.add(rest);
          }
        }
      }
      return Array.from(result).sort();
    },

    async listFiles(dirSegments) {
      await hydrateFromIdb();
      const clean = normalizeSegments(dirSegments);
      const prefix = clean.join("/");
      const result = [];
      for (const key of files.keys()) {
        if (!prefix) {
          if (!key.includes("/")) result.push(key);
        } else if (key.startsWith(`${prefix}/`)) {
          const rest = key.slice(prefix.length + 1);
          if (rest && !rest.includes("/")) {
            result.push(rest);
          }
        }
      }
      return result.sort();
    },

    async readTextFile(segments) {
      await hydrateFromIdb();
      const key = normalizeSegments(segments).join("/");
      if (!files.has(key)) {
        return { ok: false, missing: true };
      }
      return { ok: true, text: files.get(key) };
    },

    async readJsonSafe(segments) {
      const res = await this.readTextFile(segments);
      if (!res.ok) return res;
      try {
        return { ok: true, data: JSON.parse(res.text) };
      } catch (err) {
        return {
          ok: false,
          missing: false,
          corrupted: true,
          error: `Corrupted JSON file (${segments.join("/")}): ${err?.message || "parse failure"}`,
        };
      }
    },

    async writeTextFile(segments, text, { overwrite = true } = {}) {
      await hydrateFromIdb();
      const clean = normalizeSegments(segments);
      const key = clean.join("/");
      if (!overwrite && files.has(key)) {
        throw new Error(`Refusing to overwrite existing local file: ${key}`);
      }
      registerDirHierarchy(clean.slice(0, -1));
      files.set(key, text);
      await flushToIdb();
    },

    async writeJsonSafe(segments, data, { overwrite = true } = {}) {
      await this.writeTextFile(segments, JSON.stringify(data, null, 2), { overwrite });
    },

    async removeDir(dirSegments) {
      await hydrateFromIdb();
      const clean = normalizeSegments(dirSegments);
      if (clean.length === 0) {
        throw new Error("Refusing to remove the root AdPilot folder.");
      }
      const prefix = clean.join("/");
      for (const key of Array.from(files.keys())) {
        if (key === prefix || key.startsWith(`${prefix}/`)) {
          files.delete(key);
        }
      }
      for (const d of Array.from(dirs)) {
        if (d === prefix || d.startsWith(`${prefix}/`)) {
          dirs.delete(d);
        }
      }
      await flushToIdb();
    },
  };
}

export function setStorageDriverOverride(driver) {
  customDriverOverride = driver || null;
}

export function getStorageDriverOverride() {
  return customDriverOverride;
}

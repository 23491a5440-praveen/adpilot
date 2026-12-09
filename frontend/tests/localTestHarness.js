import { flushPromises } from "@vue/test-utils";
import { createVirtualTreeDriver, setStorageDriverOverride } from "../src/local/fsDriver";
import { loginLocalAccount, registerLocalAccount } from "../src/local/localRepository";
import { storageStore } from "../src/local/storageStore";
import { authStore } from "../src/stores/auth";

export async function waitForCondition(predicate, timeoutMs = 4000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    await flushPromises();
    try {
      if (predicate()) return;
    } catch {
      // keep polling until condition passes
    }
    await new Promise((resolve) => setTimeout(resolve, 15));
  }
  await flushPromises();
}

export async function setupLocalTestWorkspace({
  email = "tester@adpilot.local",
  fullName = "Test Marketer",
  password = "StrongPass123",
  createAccount = true,
} = {}) {
  try {
    localStorage.clear();
    sessionStorage.clear();
  } catch {
    // ignore
  }
  authStore.clearSession("");
  storageStore.clearActiveSessionKey();
  storageStore.clearCorruptionWarnings();

  const driver = createVirtualTreeDriver({
    mode: "memory",
    folderName: "Laptop_AdPilot",
    simulateLaptopFolder: true,
  });
  setStorageDriverOverride(driver);
  await storageStore.initStorage();

  if (!createAccount) {
    return { driver, auth: null };
  }

  const auth = await registerLocalAccount({
    full_name: fullName,
    email,
    password,
  });
  authStore.setSession(auth);
  return { driver, auth };
}

export async function loginTestUser({ email, password }) {
  const auth = await loginLocalAccount({ email, password });
  authStore.setSession(auth);
  return auth;
}

export function teardownLocalTestWorkspace() {
  authStore.clearSession("");
  storageStore.clearActiveSessionKey();
  storageStore.clearCorruptionWarnings();
  storageStore.state.initialized = false;
  storageStore.state.mode = "unselected";
  storageStore.state.folderName = "";
  storageStore.state.permissionState = "needs_selection";
  storageStore.state.hasSavedHandle = false;
  setStorageDriverOverride(null);
  try {
    localStorage.clear();
    sessionStorage.clear();
  } catch {
    // ignore
  }
}

/**
 * Create a realistic in-memory FileSystemDirectoryHandle mock implementing the
 * Web File System Access API (getDirectoryHandle, getFileHandle, entries,
 * removeEntry, queryPermission, requestPermission) for integration testing.
 */
export function createMockDirectoryHandle(name = "Documents") {
  const tree = { kind: "directory", name, dirs: new Map(), files: new Map() };
  let permission = "granted";

  function wrapFileHandle(fileName, node) {
    return {
      kind: "file",
      name: fileName,
      async getFile() {
        return {
          name: fileName,
          async text() {
            return node.content;
          },
        };
      },
      async createWritable() {
        let buffer = "";
        return {
          async write(chunk) {
            buffer += String(chunk);
          },
          async close() {
            node.content = buffer;
          },
        };
      },
    };
  }

  function wrapDirHandle(dirName, dirNode) {
    return {
      kind: "directory",
      name: dirName,
      async queryPermission() {
        return permission;
      },
      async requestPermission() {
        return permission;
      },
      async getDirectoryHandle(childName, options = {}) {
        if (!dirNode.dirs.has(childName)) {
          if (!options.create) {
            const err = new Error(`Directory not found: ${childName}`);
            err.name = "NotFoundError";
            throw err;
          }
          dirNode.dirs.set(childName, {
            kind: "directory",
            name: childName,
            dirs: new Map(),
            files: new Map(),
          });
        }
        return wrapDirHandle(childName, dirNode.dirs.get(childName));
      },
      async getFileHandle(childName, options = {}) {
        if (!dirNode.files.has(childName)) {
          if (!options.create) {
            const err = new Error(`File not found: ${childName}`);
            err.name = "NotFoundError";
            throw err;
          }
          dirNode.files.set(childName, { content: "" });
        }
        return wrapFileHandle(childName, dirNode.files.get(childName));
      },
      async removeEntry(childName) {
        if (!dirNode.dirs.delete(childName) && !dirNode.files.delete(childName)) {
          const err = new Error(`Entry not found: ${childName}`);
          err.name = "NotFoundError";
          throw err;
        }
      },
      async *entries() {
        for (const [dName, dVal] of dirNode.dirs.entries()) {
          yield [dName, wrapDirHandle(dName, dVal)];
        }
        for (const [fName, fVal] of dirNode.files.entries()) {
          yield [fName, wrapFileHandle(fName, fVal)];
        }
      },
    };
  }

  const handle = wrapDirHandle(name, tree);
  handle.__setPermission = (next) => {
    permission = next;
  };
  handle.__tree = tree;
  return handle;
}

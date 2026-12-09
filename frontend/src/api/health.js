import { storageStore } from "../local/storageStore";

/**
 * Report local-first storage, folder permission, and Web Crypto engine status
 * without making any external HTTP requests.
 */
export async function fetchHealthStatus() {
  if (!storageStore.state.initialized) {
    await storageStore.initStorage();
  }

  const connected = storageStore.isConnected.value;
  const modeLabel = storageStore.storageModeLabel.value;
  const folderName = storageStore.state.folderName || "Not selected";
  const perm = storageStore.state.permissionState;

  return {
    service: "AdPilot Local-First Engine",
    version: "0.1.0",
    environment: "local-first-static",
    api_status: "running",
    database_status: connected ? "connected" : perm === "prompt" ? "warning" : "unavailable",
    database_detail: connected
      ? `${modeLabel} — Folder: '${folderName}' (${storageStore.state.activeAccountId || "ready"}), AES-256-GCM encryption active, zero cloud uploads.`
      : `Storage permission '${perm}' — Reconnect your AdPilot folder in Settings or sign in.`,
  };
}

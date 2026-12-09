import {
  getLocalCurrentUser,
  loginLocalAccount,
  logoutLocalAccount,
  recoverLocalAccountWithKey,
  registerLocalAccount,
  regenerateLocalRecoveryKey,
  unlockCurrentWorkspace,
} from "../local/localRepository";
import { authStore } from "../stores/auth";

/**
 * Register a new local AdPilot account inside the user's selected device folder.
 */
export function registerUser(payload) {
  return registerLocalAccount(payload);
}

/**
 * Authenticate an existing user locally against encrypted account.json.
 */
export function loginUser(payload) {
  return loginLocalAccount(payload);
}

/**
 * Unlock the active workspace encryption key after browser reopen.
 */
export function unlockWorkspace(password) {
  return unlockCurrentWorkspace(password);
}

/**
 * Clear the active local session and workspace encryption key.
 */
export async function logoutUser() {
  const res = await logoutLocalAccount();
  authStore.clearSession("");
  return res;
}

/**
 * Read the authenticated user's decrypted profile from local storage.
 */
export function getCurrentUser() {
  return getLocalCurrentUser();
}

/**
 * Local recovery does not send requests to external email servers.
 */
export async function requestPasswordReset() {
  return {
    message:
      "AdPilot stores accounts locally on your device without external servers. Reset your password locally using your AdPilot folder and Local Recovery Key.",
    dev_reset_url: null,
  };
}

/**
 * Reset a local account password using the account's Local Recovery Key.
 */
export function confirmPasswordReset(payload) {
  return recoverLocalAccountWithKey(payload);
}

/**
 * Rotate/regenerate a Local Recovery Key while authenticated.
 */
export function rotateRecoveryKey(currentPassword) {
  return regenerateLocalRecoveryKey(currentPassword);
}

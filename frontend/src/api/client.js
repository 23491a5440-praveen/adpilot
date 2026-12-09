/**
 * Local-First network boundary guard.
 *
 * External HTTP API transmission for user accounts, campaigns, analytics,
 * reports, alerts, and settings is disabled in Stage 9C Local-First mode so
 * private user data stays strictly on the user's device.
 */

export const LOCAL_FIRST_MODE = true;
export const API_BASE_URL = "local://device-storage";

export async function apiRequest(path) {
  throw new Error(
    `External API transmission (${path}) is disabled in AdPilot Local-First mode. All data stays on your device.`
  );
}

import {
  fetchLocalPlatforms,
  fetchLocalSettings,
  saveLocalSettings,
  toggleLocalPlatformStatus,
} from "../local/localRepository";

export function fetchSettings() {
  return fetchLocalSettings();
}

export function saveSettings(payload) {
  return saveLocalSettings(payload);
}

export function fetchPlatforms() {
  return fetchLocalPlatforms();
}

export function togglePlatformStatus(platformId, isActive) {
  return toggleLocalPlatformStatus(platformId, isActive);
}

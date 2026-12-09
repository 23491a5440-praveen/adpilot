import {
  evaluateAllLocalAlerts,
  getLocalAlerts,
  markLocalAlertRead,
} from "../local/localRepository";

export function fetchAlerts(options = {}) {
  return getLocalAlerts(options);
}

export function evaluateAlerts() {
  return evaluateAllLocalAlerts();
}

export function markAlertRead(alertId, isRead = true) {
  return markLocalAlertRead(alertId, isRead);
}

import {
  addLocalCampaignMetric,
  createLocalCampaign,
  deleteLocalCampaign,
  getLocalCampaign,
  listLocalCampaigns,
  updateLocalCampaign,
} from "../local/localRepository";

/**
 * Retrieve paginated campaigns from the active user's local account folder.
 */
export function listCampaigns(options = {}) {
  return listLocalCampaigns(options);
}

/**
 * Retrieve a single campaign by ID from local storage.
 */
export function getCampaign(campaignId) {
  return getLocalCampaign(campaignId);
}

/**
 * Create a new isolated campaign folder and local files.
 */
export function createCampaign(payload) {
  return createLocalCampaign(payload);
}

/**
 * Update an existing campaign's local files.
 */
export function updateCampaign(campaignId, payload) {
  return updateLocalCampaign(campaignId, payload);
}

/**
 * Delete an owned campaign folder and its local files.
 */
export function deleteCampaign(campaignId) {
  return deleteLocalCampaign(campaignId);
}

/**
 * Record daily performance metrics directly into the campaign's local analytics.json.
 */
export function addCampaignMetric(campaignId, metricPayload) {
  return addLocalCampaignMetric(campaignId, metricPayload);
}

import { computeOptimizerPlan } from "../local/analyticsEngine";
import { getLocalAnalyticsData } from "../local/localRepository";

export function fetchOptimizerRecommendations(filters = {}) {
  return getLocalAnalyticsData(computeOptimizerPlan, filters);
}

export async function fetchOptimizerAllocationSummary(filters = {}) {
  const res = await getLocalAnalyticsData(computeOptimizerPlan, filters);
  return res.allocation_summary;
}

export async function fetchCampaignRecommendation(campaignId, filters = {}) {
  const res = await getLocalAnalyticsData(computeOptimizerPlan, {
    ...filters,
    campaignId,
  });
  const match = res.recommendations?.[0];
  if (!match) {
    throw new Error(`Campaign with ID ${campaignId} was not found.`);
  }
  return match;
}

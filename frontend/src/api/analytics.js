import {
  computeAnalyticsOverview,
  computeBudgetSummary,
  computeCampaignComparison,
  computeCampaignPerformance,
} from "../local/analyticsEngine";
import { getLocalAnalyticsData } from "../local/localRepository";

export function fetchAnalyticsOverview(filters = {}) {
  return getLocalAnalyticsData(computeAnalyticsOverview, filters);
}

export function fetchCampaignPerformance(filters = {}) {
  return getLocalAnalyticsData(computeCampaignPerformance, filters);
}

export function fetchCampaignComparison(filters = {}) {
  return getLocalAnalyticsData(computeCampaignComparison, filters);
}

export function fetchBudgetSummary(filters = {}) {
  return getLocalAnalyticsData(computeBudgetSummary, filters);
}

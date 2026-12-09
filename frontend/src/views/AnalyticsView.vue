<script setup>
import { computed, onMounted, ref } from "vue";
import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  DollarSign,
  MousePointerClick,
  Percent,
  RefreshCw,
  TrendingUp,
} from "lucide-vue-next";

import {
  fetchAnalyticsOverview,
  fetchBudgetSummary,
  fetchCampaignComparison,
  fetchCampaignPerformance,
} from "../api/analytics";
import BudgetUtilizationChart from "../components/charts/BudgetUtilizationChart.vue";
import PerformanceChart from "../components/charts/PerformanceChart.vue";
import DemoNoticeBanner from "../components/common/DemoNoticeBanner.vue";
import KpiCard from "../components/common/KpiCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { formatCurrency, formatNumber, formatPercent } from "../utils/formatters";

const startDate = ref("");
const endDate = ref("");
const selectedPlatform = ref("");

const loading = ref(false);
const errorMessage = ref("");

const overview = ref(null);
const performance = ref(null);
const comparison = ref(null);
const budgetSummary = ref(null);

const chartSeries = computed(() => {
  const series = performance.value?.series || [];
  return {
    labels: series.map((p) => p.recorded_date),
    clicks: series.map((p) => p.clicks),
    conversions: series.map((p) => p.conversions),
  };
});

const budgetChartItems = computed(() => {
  const platforms = budgetSummary.value?.by_platform || [];
  return platforms.map((p) => ({
    name: p.platform_name,
    allocated: Number(p.total_budget || 0),
    spent: Number(p.total_spend || 0),
  }));
});

function formatOptionalCurrency(value) {
  return value === null || value === undefined ? "—" : formatCurrency(value);
}

function formatRoas(value, available) {
  if (!available || value === null || value === undefined) return "Unavailable";
  return `${Number(value).toFixed(2)}x`;
}

async function loadAnalytics() {
  if (startDate.value && endDate.value && endDate.value < startDate.value) {
    errorMessage.value = "End date must not be earlier than start date.";
    return;
  }

  loading.value = true;
  errorMessage.value = "";

  const filters = {
    startDate: startDate.value,
    endDate: endDate.value,
    platform: selectedPlatform.value,
  };

  try {
    const [overviewRes, performanceRes, comparisonRes, budgetRes] = await Promise.all([
      fetchAnalyticsOverview(filters),
      fetchCampaignPerformance(filters),
      fetchCampaignComparison(filters),
      fetchBudgetSummary(filters),
    ]);

    overview.value = overviewRes;
    performance.value = performanceRes;
    comparison.value = comparisonRes;
    budgetSummary.value = budgetRes;
  } catch (err) {
    overview.value = null;
    performance.value = null;
    comparison.value = null;
    budgetSummary.value = null;
    errorMessage.value =
      err instanceof Error
        ? err.message
        : "Unable to load analytics from your local account folder.";
  } finally {
    loading.value = false;
  }
}

function resetFilters() {
  startDate.value = "";
  endDate.value = "";
  selectedPlatform.value = "";
  loadAnalytics();
}

onMounted(() => {
  loadAnalytics();
});
</script>

<template>
  <div class="page-stack">
    <section class="card toolbar">
      <div class="filters">
        <label class="filter-field">
          <span>Start Date</span>
          <input
            v-model="startDate"
            type="date"
            class="input"
            aria-label="Filter start date"
          />
        </label>

        <label class="filter-field">
          <span>End Date</span>
          <input
            v-model="endDate"
            type="date"
            class="input"
            aria-label="Filter end date"
          />
        </label>

        <label class="filter-field">
          <span>Platform</span>
          <select
            v-model="selectedPlatform"
            class="select"
            aria-label="Filter by platform"
          >
            <option value="">All Platforms</option>
            <option value="google_ads">Google Ads</option>
            <option value="instagram">Instagram</option>
            <option value="youtube">YouTube</option>
          </select>
        </label>
      </div>

      <div class="actions">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          @click="resetFilters"
        >
          Reset
        </button>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="loading"
          @click="loadAnalytics"
        >
          <RefreshCw :size="15" />
          <span>{{ loading ? "Loading..." : "Apply Filters" }}</span>
        </button>
      </div>
    </section>

    <section v-if="loading" class="card state-box">
      <RefreshCw :size="24" class="spin state-icon" />
      <h3>Calculating advertising analytics...</h3>
      <p>Aggregating local metrics from your encrypted campaign folders.</p>
      <div class="skeleton-grid" aria-hidden="true">
        <div class="skeleton-block skeleton-card" />
        <div class="skeleton-block skeleton-card" />
        <div class="skeleton-block skeleton-card" />
      </div>
    </section>

    <section v-else-if="errorMessage" class="card state-box error">
      <AlertCircle :size="26" class="state-icon" />
      <h3>Could not load analytics</h3>
      <p>{{ errorMessage }}</p>
      <p class="state-hint">
        Verify your local AdPilot folder permission is connected and your workspace is unlocked.
      </p>
      <button type="button" class="btn btn-primary" @click="loadAnalytics">
        Retry Request
      </button>
    </section>

    <section v-else-if="overview && overview.total_campaigns === 0" class="card state-box">
      <BarChart3 :size="26" class="state-icon" />
      <h3>No campaign analytics available</h3>
      <p>
        Create campaigns and record performance metrics (or run the database seeder)
        to view calculated analytics here.
      </p>
    </section>

    <template v-else-if="overview">
      <DemoNoticeBanner
        v-if="overview.includes_simulated_data"
        title="Simulated Advertising Data"
        :message="overview.data_source_note"
      />

      <section class="kpi-grid">
        <KpiCard
          label="Total Spend"
          :value="formatCurrency(overview.total_spend)"
          :helper="`${formatCurrency(overview.remaining_budget)} remaining of ${formatCurrency(overview.total_budget)}`"
          :icon="DollarSign"
          tone="warning"
        />
        <KpiCard
          label="Budget Utilization"
          :value="formatPercent(overview.budget_utilization_pct, 1)"
          :helper="`${overview.active_campaigns} active of ${overview.total_campaigns} campaigns`"
          :icon="Percent"
          tone="primary"
        />
        <KpiCard
          label="CTR / Conversion Rate"
          :value="formatPercent(overview.ctr_pct, 2)"
          :helper="`${formatNumber(overview.total_clicks)} clicks · ${formatPercent(overview.conversion_rate_pct, 2)} conv. rate`"
          :icon="MousePointerClick"
          tone="info"
        />
        <KpiCard
          label="CPC / CPA"
          :value="formatOptionalCurrency(overview.cpc)"
          :helper="`CPA: ${formatOptionalCurrency(overview.cpa)} (${formatNumber(overview.total_conversions)} conv.)`"
          :icon="BarChart3"
          tone="primary"
        />
        <KpiCard
          label="Simulated ROAS"
          :value="formatRoas(overview.roas, overview.roas_available)"
          :helper="overview.roas_available ? `Revenue: ${formatCurrency(overview.revenue)}` : (overview.roas_note || 'Revenue unavailable')"
          :icon="TrendingUp"
          tone="success"
        />
      </section>

      <section class="charts-grid">
        <article class="card panel">
          <div class="panel-header">
            <div>
              <h2>Daily Campaign Performance</h2>
              <p class="panel-sub">
                Aggregated clicks and conversions by recorded date
              </p>
            </div>
            <span v-if="overview.includes_simulated_data" class="sim-chip">
              Simulated
            </span>
          </div>

          <div v-if="chartSeries.labels.length === 0" class="chart-empty">
            No daily metric rows recorded in the selected date range.
          </div>
          <PerformanceChart
            v-else
            :labels="chartSeries.labels"
            :clicks="chartSeries.clicks"
            :conversions="chartSeries.conversions"
          />
        </article>

        <article class="card panel">
          <div class="panel-header">
            <div>
              <h2>Platform Budget Utilization</h2>
              <p class="panel-sub">Allocated budget vs. spend across platforms</p>
            </div>
          </div>

          <div v-if="budgetChartItems.length === 0" class="chart-empty">
            No platform budget data available.
          </div>
          <BudgetUtilizationChart v-else :items="budgetChartItems" />
        </article>
      </section>

      <section
        v-if="budgetSummary && budgetSummary.overspending_campaigns.length > 0"
        class="card panel"
      >
        <div class="panel-header">
          <div class="warn-title">
            <AlertTriangle :size="18" class="warn-icon" />
            <div>
              <h2>High Budget Utilization (&ge; 85%)</h2>
              <p class="panel-sub">
                Campaigns approaching or exceeding their allocated total budget
              </p>
            </div>
          </div>
        </div>

        <div class="overspend-grid">
          <div
            v-for="item in budgetSummary.overspending_campaigns"
            :key="item.campaign_id"
            class="overspend-item"
          >
            <div>
              <div class="cell-strong">{{ item.campaign_name }}</div>
              <div class="panel-sub">{{ item.platform_name }}</div>
            </div>
            <div class="overspend-nums">
              <strong>{{ formatPercent(item.budget_utilization_pct, 1) }}</strong>
              <span class="panel-sub">
                {{ formatCurrency(item.total_spend) }} / {{ formatCurrency(item.total_budget) }}
              </span>
            </div>
          </div>
        </div>
      </section>

      <article v-if="comparison" class="card panel">
        <div class="panel-header">
          <div>
            <h2>Campaign Performance Comparison</h2>
            <p class="panel-sub">
              Calculated metrics per campaign sorted by spend
            </p>
          </div>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Campaign</th>
                <th>Platform</th>
                <th>Status</th>
                <th>Spend / Budget</th>
                <th>Impressions</th>
                <th>Clicks</th>
                <th>CTR</th>
                <th>CPC</th>
                <th>Conv.</th>
                <th>CPA</th>
                <th>Revenue</th>
                <th>ROAS</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in comparison.campaigns" :key="row.campaign_id">
                <td class="cell-strong">{{ row.campaign_name }}</td>
                <td>{{ row.platform_name }}</td>
                <td><StatusBadge :value="row.status" /></td>
                <td>
                  {{ formatCurrency(row.spend) }}
                  <span class="muted-sub">
                    / {{ formatCurrency(row.total_budget) }} ({{ formatPercent(row.budget_utilization_pct, 0) }})
                  </span>
                </td>
                <td>{{ formatNumber(row.impressions) }}</td>
                <td>{{ formatNumber(row.clicks) }}</td>
                <td>{{ formatPercent(row.ctr_pct, 2) }}</td>
                <td>{{ formatOptionalCurrency(row.cpc) }}</td>
                <td>{{ formatNumber(row.conversions) }}</td>
                <td>{{ formatOptionalCurrency(row.cpa) }}</td>
                <td>{{ formatCurrency(row.revenue) }}</td>
                <td>{{ formatRoas(row.roas, row.roas_available) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>
    </template>
  </div>
</template>

<style scoped>
.toolbar {
  padding: 1rem 1.25rem;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 1rem;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.85rem;
}

.filter-field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.actions {
  display: flex;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 1rem;
}

.charts-grid {
  display: grid;
  grid-template-columns: 1.3fr 1fr;
  gap: 1.25rem;
}

.chart-empty {
  height: 220px;
  display: grid;
  place-items: center;
  color: var(--text-muted);
  font-size: 0.875rem;
  background-color: var(--bg-page);
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-md);
}

.warn-title {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.warn-icon {
  color: var(--warning);
}

.overspend-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 0.85rem;
}

.overspend-item {
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--warning);
  background-color: #f3f4f6;
  border-radius: var(--radius-md);
  padding: 0.85rem 1rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}

.overspend-nums {
  text-align: right;
  display: flex;
  flex-direction: column;
}

.cell-strong {
  font-weight: 600;
}

.muted-sub {
  font-size: 0.78rem;
  color: var(--text-muted);
}

@media (max-width: 1200px) {
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .charts-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .kpi-grid {
    grid-template-columns: 1fr;
  }
}
</style>

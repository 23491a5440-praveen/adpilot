<script setup>
import { computed, onMounted, ref } from "vue";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  DollarSign,
  Eye,
  LineChart,
  Megaphone,
  MousePointerClick,
  Percent,
  PieChart,
  RefreshCw,
  SlidersHorizontal,
  TrendingUp,
  Wallet,
} from "lucide-vue-next";

import {
  fetchAnalyticsOverview,
  fetchBudgetSummary,
  fetchCampaignComparison,
  fetchCampaignPerformance,
} from "../api/analytics";
import BudgetUtilizationChart from "../components/charts/BudgetUtilizationChart.vue";
import PerformanceChart from "../components/charts/PerformanceChart.vue";
import AdPilotLogo from "../components/common/AdPilotLogo.vue";
import DemoNoticeBanner from "../components/common/DemoNoticeBanner.vue";
import KpiCard from "../components/common/KpiCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import DemoCampaignPreview from "../components/dashboard/DemoCampaignPreview.vue";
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

const topPerformingCampaigns = computed(() => {
  const items = [...(comparison.value?.campaigns || [])];
  return items
    .sort((a, b) => {
      if (b.conversions !== a.conversions) return b.conversions - a.conversions;
      return b.clicks - a.clicks;
    })
    .slice(0, 5);
});

const hasActiveFilters = computed(
  () => Boolean(startDate.value || endDate.value || selectedPlatform.value)
);

function formatOptionalCurrency(value) {
  return value === null || value === undefined ? "—" : formatCurrency(value);
}

function formatRoas(value, available) {
  if (!available || value === null || value === undefined) return "Unavailable";
  return `${Number(value).toFixed(2)}x`;
}

function clampPct(value) {
  const num = Number(value || 0);
  if (Number.isNaN(num)) return 0;
  return Math.max(0, Math.min(100, num));
}

async function loadDashboard() {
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
        : "Unable to load live dashboard analytics from your local account folder.";
  } finally {
    loading.value = false;
  }
}

function resetFilters() {
  startDate.value = "";
  endDate.value = "";
  selectedPlatform.value = "";
  loadDashboard();
}

onMounted(() => {
  loadDashboard();
});
</script>

<template>
  <div class="page-stack">
    <!-- Workspace Filter & Command Toolbar -->
    <section class="card toolbar">
      <div class="toolbar-left">
        <div class="toolbar-label">
          <span class="toolbar-icon-badge" aria-hidden="true">
            <SlidersHorizontal :size="14" />
          </span>
          <div>
            <div class="toolbar-heading">Analytics Scope</div>
            <div class="toolbar-caption">Filter campaign metrics by date or channel</div>
          </div>
        </div>

        <div class="filters">
          <label class="filter-field">
            <span>Start Date</span>
            <input
              v-model="startDate"
              type="date"
              class="input"
              aria-label="Dashboard start date"
            />
          </label>

          <label class="filter-field">
            <span>End Date</span>
            <input
              v-model="endDate"
              type="date"
              class="input"
              aria-label="Dashboard end date"
            />
          </label>

          <label class="filter-field">
            <span>Platform</span>
            <select
              v-model="selectedPlatform"
              class="select"
              aria-label="Dashboard platform filter"
            >
              <option value="">All Platforms</option>
              <option value="google_ads">Google Ads</option>
              <option value="instagram">Instagram</option>
              <option value="youtube">YouTube</option>
            </select>
          </label>
        </div>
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
          @click="loadDashboard"
        >
          <RefreshCw :size="15" :class="{ spin: loading }" />
          <span>{{ loading ? "Refreshing..." : "Apply Filters" }}</span>
        </button>
      </div>
    </section>

    <!-- Loading State -->
    <section v-if="loading" class="card state-box">
      <div class="state-emblem">
        <AdPilotLogo variant="icon" theme="light" size="lg" />
      </div>
      <h3>Loading dashboard analytics...</h3>
      <p>Computing live metrics locally from your encrypted campaign folders.</p>
      <div class="skeleton-grid" aria-hidden="true">
        <div class="skeleton-block skeleton-card" />
        <div class="skeleton-block skeleton-card" />
        <div class="skeleton-block skeleton-card" />
      </div>
    </section>

    <!-- Error State -->
    <section v-else-if="errorMessage" class="card state-box error">
      <div class="state-emblem state-emblem-error" aria-hidden="true">
        <AlertCircle :size="26" />
      </div>
      <h3>Could not load dashboard analytics</h3>
      <p>{{ errorMessage }}</p>
      <p class="state-hint">
        Verify your local AdPilot folder permission is connected and your workspace is unlocked.
      </p>
      <button type="button" class="btn btn-primary" @click="loadDashboard">
        Retry Request
      </button>
    </section>

    <!-- Empty Actual Campaigns State + Clearly Separated Sample Campaign Preview -->
    <template v-else-if="overview && overview.total_campaigns === 0">
      <section class="card state-box empty-hero">
        <div class="state-emblem">
          <AdPilotLogo variant="icon" theme="light" size="lg" />
        </div>
        <span class="empty-pill">Actual Campaigns: 0</span>
        <h3>{{ hasActiveFilters ? "No matching real campaigns" : "No real campaigns yet" }}</h3>
        <p>
          {{
            hasActiveFilters
              ? "No actual campaigns in your workspace matched the selected date or platform filters."
              : "Your workspace does not contain any real campaign records yet. Create your first campaign to track live portfolio analytics below, or explore the clearly labelled sample campaign preview."
          }}
        </p>
        <div class="empty-actions">
          <RouterLink to="/campaigns" class="btn btn-primary">
            <span>Go to Campaigns</span>
            <ArrowUpRight :size="15" />
          </RouterLink>
          <button
            v-if="hasActiveFilters"
            type="button"
            class="btn btn-secondary"
            @click="resetFilters"
          >
            Clear Filters
          </button>
        </div>
      </section>

      <DemoCampaignPreview v-if="!hasActiveFilters" />
    </template>

    <!-- Live Analytics Dashboard -->
    <template v-else-if="overview">
      <DemoNoticeBanner
        v-if="overview.includes_simulated_data"
        title="Simulated Advertising Data Included"
        :message="overview.data_source_note"
      />

      <!-- Section 1: Portfolio & Spend Overview -->
      <section class="dashboard-section">
        <div class="section-header-row">
          <div>
            <h2 class="section-title">Portfolio Overview</h2>
            <p class="section-subtitle">
              Campaign scale, allocated budgets, spend pacing, and total conversions
            </p>
          </div>
          <span class="scope-pill">
            {{ formatNumber(overview.active_campaigns) }} Active of {{ formatNumber(overview.total_campaigns) }}
          </span>
        </div>

        <div class="kpi-grid" aria-label="Budget and Campaign KPIs">
          <KpiCard
            label="Total Campaigns"
            :value="formatNumber(overview.total_campaigns)"
            :helper="`${formatNumber(overview.active_campaigns)} active campaigns`"
            :icon="Megaphone"
            tone="primary"
            emphasis="primary"
          />
          <KpiCard
            label="Total Budget"
            :value="formatCurrency(overview.total_budget)"
            :helper="`${formatCurrency(overview.remaining_budget)} remaining budget`"
            :icon="Wallet"
            tone="info"
            emphasis="primary"
          />
          <KpiCard
            label="Total Spend"
            :value="formatCurrency(overview.total_spend)"
            :helper="`${formatPercent(overview.budget_utilization_pct, 1)} budget utilized`"
            :icon="DollarSign"
            tone="warning"
            emphasis="primary"
          />
          <KpiCard
            label="Impressions & Clicks"
            :value="formatNumber(overview.total_impressions)"
            :helper="`${formatNumber(overview.total_clicks)} total clicks`"
            :icon="Eye"
            tone="primary"
            emphasis="primary"
          />
          <KpiCard
            label="Total Conversions"
            :value="formatNumber(overview.total_conversions)"
            :helper="`${formatPercent(overview.conversion_rate_pct, 2)} conversion rate`"
            :icon="CheckCircle2"
            tone="success"
            emphasis="primary"
          />
        </div>
      </section>

      <!-- Section 2: Efficiency & Unit Economics -->
      <section class="dashboard-section">
        <div class="section-header-row">
          <div>
            <h2 class="section-title">Efficiency &amp; Unit Economics</h2>
            <p class="section-subtitle">
              Acquisition rates, cost per action, pacing utilization, and return on ad spend
            </p>
          </div>
          <RouterLink to="/optimizer" class="link-action">
            <span>Inspect Optimizer</span>
            <ArrowUpRight :size="14" />
          </RouterLink>
        </div>

        <div class="kpi-grid secondary" aria-label="Efficiency KPIs">
          <KpiCard
            label="Click-Through Rate (CTR)"
            :value="formatPercent(overview.ctr_pct, 2)"
            helper="Clicks / Impressions"
            :icon="MousePointerClick"
            tone="info"
            emphasis="secondary"
          />
          <KpiCard
            label="Cost Per Click (CPC)"
            :value="formatOptionalCurrency(overview.cpc)"
            helper="Total Spend / Clicks"
            :icon="DollarSign"
            tone="primary"
            emphasis="secondary"
          />
          <KpiCard
            label="Cost Per Acquisition (CPA)"
            :value="formatOptionalCurrency(overview.cpa)"
            helper="Total Spend / Conversions"
            :icon="BarChart3"
            tone="warning"
            emphasis="secondary"
          />
          <KpiCard
            label="Budget Utilization"
            :value="formatPercent(overview.budget_utilization_pct, 1)"
            :helper="`${formatCurrency(overview.total_spend)} of ${formatCurrency(overview.total_budget)}`"
            :icon="Percent"
            tone="primary"
            emphasis="secondary"
            :progress-pct="Number(overview.budget_utilization_pct || 0)"
          />
          <KpiCard
            label="ROAS"
            :value="formatRoas(overview.roas, overview.roas_available)"
            :helper="overview.roas_available ? `Revenue: ${formatCurrency(overview.revenue)}` : (overview.roas_note || 'Revenue unavailable')"
            :icon="TrendingUp"
            tone="success"
            emphasis="secondary"
          />
        </div>
      </section>

      <!-- Section 3: Performance & Platform Charts -->
      <section class="charts-grid">
        <article class="card panel">
          <div class="panel-header">
            <div class="panel-title-wrap">
              <span class="panel-icon-badge" aria-hidden="true">
                <LineChart :size="16" />
              </span>
              <div>
                <h2>Daily Campaign Performance</h2>
                <p class="panel-sub">Clicks and conversions aggregated by recorded date</p>
              </div>
            </div>
            <span v-if="overview.includes_simulated_data" class="sim-chip">Simulated</span>
          </div>

          <div v-if="chartSeries.labels.length === 0" class="chart-empty">
            <div class="empty-mini-icon" aria-hidden="true">
              <LineChart :size="20" />
            </div>
            <strong>No daily metrics in this view</strong>
            <p>No daily performance records matched the selected date range or platform.</p>
            <button
              v-if="hasActiveFilters"
              type="button"
              class="btn btn-secondary btn-sm"
              @click="resetFilters"
            >
              Reset Filters
            </button>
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
            <div class="panel-title-wrap">
              <span class="panel-icon-badge dark" aria-hidden="true">
                <PieChart :size="16" />
              </span>
              <div>
                <h2>Platform Budget Comparison</h2>
                <p class="panel-sub">Allocated budget vs. spend across platforms</p>
              </div>
            </div>
          </div>

          <div v-if="budgetChartItems.length === 0" class="chart-empty">
            <div class="empty-mini-icon" aria-hidden="true">
              <BarChart3 :size="20" />
            </div>
            <strong>No platform budget records available</strong>
            <p>Add campaigns across Google Ads, Instagram, or YouTube to compare spend pacing.</p>
          </div>
          <BudgetUtilizationChart v-else :items="budgetChartItems" />
        </article>
      </section>

      <!-- Section 4: Top Campaigns & Actionable Alerts -->
      <section class="bottom-grid">
        <article class="card panel">
          <div class="panel-header">
            <div>
              <h2>Top-Performing Campaigns</h2>
              <p class="panel-sub">Ranked by recorded conversions and clicks</p>
            </div>
            <RouterLink to="/analytics" class="link-action">
              <span>Full Analytics</span>
              <ArrowUpRight :size="14" />
            </RouterLink>
          </div>

          <div v-if="topPerformingCampaigns.length === 0" class="chart-empty">
            <div class="empty-mini-icon" aria-hidden="true">
              <Megaphone :size="20" />
            </div>
            <strong>No campaigns match the active filters</strong>
            <p>Adjust your platform or date scope to inspect top-performing campaigns.</p>
          </div>

          <div v-else class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Campaign</th>
                  <th>Platform</th>
                  <th>Status</th>
                  <th>Spend / Budget</th>
                  <th>CTR</th>
                  <th>Conversions</th>
                  <th>ROAS</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, index) in topPerformingCampaigns" :key="item.campaign_id">
                  <td>
                    <span class="rank-pill">{{ String(index + 1).padStart(2, "0") }}</span>
                  </td>
                  <td class="cell-strong">{{ item.campaign_name }}</td>
                  <td>
                    <span class="platform-pill">{{ item.platform_name }}</span>
                  </td>
                  <td><StatusBadge :value="item.status" /></td>
                  <td>
                    <div class="spend-cell">
                      <div>
                        <span class="tabular-nums">{{ formatCurrency(item.spend) }}</span>
                        <span class="muted-pct">
                          / {{ formatCurrency(item.total_budget) }}
                          ({{ formatPercent(item.budget_utilization_pct, 0) }})
                        </span>
                      </div>
                      <div class="mini-track" aria-hidden="true">
                        <div
                          class="mini-fill"
                          :style="{ width: `${clampPct(item.budget_utilization_pct)}%` }"
                        />
                      </div>
                    </div>
                  </td>
                  <td class="tabular-nums">{{ formatPercent(item.ctr_pct, 2) }}</td>
                  <td class="tabular-nums cell-strong">{{ formatNumber(item.conversions) }}</td>
                  <td class="tabular-nums">{{ formatRoas(item.roas, item.roas_available) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>

        <div class="side-panels">
          <article class="card panel">
            <div class="panel-header">
              <div class="warn-title">
                <span class="warn-icon-badge" aria-hidden="true">
                  <AlertTriangle :size="16" />
                </span>
                <div>
                  <h2>Approaching Budget Limit</h2>
                  <p class="panel-sub">Campaigns at &ge; 85% budget utilization</p>
                </div>
              </div>
              <RouterLink to="/alerts" class="link-action">
                <span>Alerts</span>
                <ArrowUpRight :size="14" />
              </RouterLink>
            </div>

            <div
              v-if="!budgetSummary || budgetSummary.overspending_campaigns.length === 0"
              class="empty-mini"
            >
              <CheckCircle2 :size="18" class="ok-icon" />
              <span>All campaigns are currently pacing below the 85% alert threshold.</span>
            </div>
            <div v-else class="limit-list">
              <div
                v-for="item in budgetSummary.overspending_campaigns"
                :key="item.campaign_id"
                class="limit-row"
              >
                <div class="limit-row-top">
                  <div>
                    <div class="cell-strong">{{ item.campaign_name }}</div>
                    <div class="panel-sub">{{ item.platform_name }}</div>
                  </div>
                  <div class="limit-right">
                    <strong class="tabular-nums">{{ formatPercent(item.budget_utilization_pct, 1) }}</strong>
                    <span class="panel-sub tabular-nums">
                      {{ formatCurrency(item.total_spend) }} / {{ formatCurrency(item.total_budget) }}
                    </span>
                  </div>
                </div>
                <div class="mini-track" aria-hidden="true">
                  <div
                    class="mini-fill warn"
                    :style="{ width: `${clampPct(item.budget_utilization_pct)}%` }"
                  />
                </div>
              </div>
            </div>
          </article>

          <article v-if="budgetSummary" class="card panel">
            <div class="panel-header">
              <div>
                <h2>Campaign Status Overview</h2>
                <p class="panel-sub">Distribution across lifecycle states</p>
              </div>
            </div>

            <div class="status-list">
              <div
                v-for="row in budgetSummary.by_status"
                :key="row.status"
                class="status-row"
              >
                <div class="status-row-top">
                  <StatusBadge :value="row.status" />
                  <span class="status-count tabular-nums">
                    {{ row.count }} ({{ formatPercent(row.share_pct, 0) }})
                  </span>
                </div>
                <div class="progress-track">
                  <div
                    class="progress-fill"
                    :class="row.status"
                    :style="{ width: `${row.share_pct}%` }"
                  />
                </div>
              </div>
            </div>
          </article>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.toolbar-left {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 1.25rem;
}

.toolbar-label {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.toolbar-icon-badge {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background-color: #172554;
  color: #ffffff;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.toolbar-heading {
  font-size: 0.85rem;
  font-weight: 700;
  color: #111827;
}

.toolbar-caption {
  font-size: 0.74rem;
  color: #6b7280;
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
  font-size: 0.76rem;
  font-weight: 600;
  color: #374151;
}

.actions {
  display: flex;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.dashboard-section {
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
}

.scope-pill {
  display: inline-flex;
  align-items: center;
  padding: 0.25rem 0.68rem;
  border-radius: 999px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  color: #172554;
  font-size: 0.74rem;
  font-weight: 600;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 1rem;
}

.charts-grid {
  display: grid;
  grid-template-columns: 1.35fr 1fr;
  gap: 1.25rem;
}

.bottom-grid {
  display: grid;
  grid-template-columns: 1.8fr 1fr;
  gap: 1.25rem;
  align-items: start;
}

.side-panels {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.panel-title-wrap {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.panel-icon-badge {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  color: #2563eb;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.panel-icon-badge.dark {
  color: #172554;
}

.link-action {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  font-size: 0.81rem;
  font-weight: 600;
  color: #2563eb;
  text-decoration: none;
  white-space: nowrap;
}

.link-action:hover {
  text-decoration: underline;
}

.chart-empty {
  padding: 2.35rem 1.25rem;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.45rem;
  color: #6b7280;
  font-size: 0.84rem;
  background-color: #f3f4f6;
  border: 1px dashed #d1d5db;
  border-radius: 8px;
}

.chart-empty strong {
  color: #111827;
  font-size: 0.9rem;
}

.empty-mini-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  color: #172554;
  display: grid;
  place-items: center;
  margin-bottom: 0.2rem;
}

.empty-mini {
  padding: 1.25rem 1rem;
  display: flex;
  align-items: center;
  gap: 0.6rem;
  color: #374151;
  font-size: 0.83rem;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

.ok-icon {
  color: #16a34a;
  flex-shrink: 0;
}

.rank-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 26px;
  height: 22px;
  border-radius: 6px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  color: #172554;
  font-size: 0.72rem;
  font-weight: 700;
}

.platform-pill {
  display: inline-flex;
  align-items: center;
  padding: 0.16rem 0.52rem;
  border-radius: 6px;
  background-color: #f3f4f6;
  color: #111827;
  font-size: 0.76rem;
  font-weight: 600;
  white-space: nowrap;
}

.spend-cell {
  display: flex;
  flex-direction: column;
  gap: 0.28rem;
  min-width: 145px;
}

.mini-track {
  height: 5px;
  width: 100%;
  border-radius: 999px;
  background-color: #f3f4f6;
  overflow: hidden;
}

.mini-fill {
  height: 100%;
  border-radius: 999px;
  background-color: #2563eb;
}

.mini-fill.warn {
  background-color: #d97706;
}

.warn-title {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.warn-icon-badge {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  color: #d97706;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.limit-list {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.limit-row {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  padding: 0.8rem 0.9rem;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #d97706;
  border-radius: 8px;
}

.limit-row-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}

.limit-right {
  text-align: right;
  display: flex;
  flex-direction: column;
}

.cell-strong {
  font-weight: 600;
  color: #111827;
}

.muted-pct {
  color: #6b7280;
  font-size: 0.77rem;
}

.status-list {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.status-row {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.status-row-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.status-count {
  font-size: 0.82rem;
  color: #374151;
  font-weight: 600;
}

.progress-track {
  height: 8px;
  width: 100%;
  border-radius: 999px;
  background-color: #f3f4f6;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 999px;
}

.progress-fill.active {
  background-color: #2563eb;
}

.progress-fill.paused {
  background-color: #d97706;
}

.progress-fill.completed {
  background-color: #172554;
}

.progress-fill.draft {
  background-color: #6b7280;
}

/* Polished Loading, Error & Empty States */
.state-box {
  padding: 3.1rem 1.5rem;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.65rem;
  color: #374151;
}

.state-emblem {
  width: 66px;
  height: 66px;
  border-radius: 14px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  display: grid;
  place-items: center;
  margin-bottom: 0.25rem;
}

.state-emblem-error {
  color: #dc2626;
}

.empty-pill {
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: #172554;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  padding: 0.2rem 0.6rem;
  border-radius: 999px;
}

.empty-actions {
  display: flex;
  gap: 0.65rem;
  flex-wrap: wrap;
  justify-content: center;
  margin-top: 0.25rem;
}

.state-box h3 {
  font-size: 1.05rem;
  color: #111827;
}

.state-box p {
  font-size: 0.875rem;
  color: #6b7280;
  max-width: 520px;
}

.state-hint {
  font-size: 0.8rem;
  color: #6b7280;
}

.spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 1200px) {
  .kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .charts-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .kpi-grid {
    grid-template-columns: 1fr;
  }
}
</style>

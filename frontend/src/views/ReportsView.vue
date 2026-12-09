<script setup>
import { computed, onMounted, ref } from "vue";
import {
  AlertCircle,
  CheckCircle2,
  DollarSign,
  Download,
  FileSpreadsheet,
  Percent,
  RefreshCw,
  Wallet,
} from "lucide-vue-next";

import { listCampaigns } from "../api/campaigns";
import { downloadReportCsv, fetchReportsSummary } from "../api/reports";
import BudgetUtilizationChart from "../components/charts/BudgetUtilizationChart.vue";
import PerformanceChart from "../components/charts/PerformanceChart.vue";
import DemoNoticeBanner from "../components/common/DemoNoticeBanner.vue";
import KpiCard from "../components/common/KpiCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import {
  formatCurrency,
  formatDateValue,
  formatNumber,
  formatPercent,
} from "../utils/formatters";

const startDate = ref("");
const endDate = ref("");
const selectedPlatform = ref("");
const selectedCampaignId = ref("");

const loading = ref(false);
const exportingType = ref("");
const errorMessage = ref("");
const exportNotice = ref(null);

const report = ref(null);
const campaignFilterOptions = ref([]);

const hasReports = computed(() => (report.value?.campaign_reports?.length || 0) > 0);

const spendingTrendChart = computed(() => {
  const daily = report.value?.spending_report?.daily_trend || [];
  return {
    labels: daily.map((d) => formatDateValue(d.recorded_date)),
    clicks: daily.map((d) => d.clicks),
    conversions: daily.map((d) => d.conversions),
  };
});

const platformBudgetChart = computed(() => {
  const platforms = report.value?.spending_report?.by_platform || [];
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

async function loadCampaignOptions() {
  try {
    const res = await listCampaigns({ page: 1, pageSize: 100 });
    campaignFilterOptions.value = res.items || [];
  } catch {
    campaignFilterOptions.value = [];
  }
}

async function loadReports() {
  if (startDate.value && endDate.value && endDate.value < startDate.value) {
    errorMessage.value = "End date must not be earlier than start date.";
    return;
  }

  loading.value = true;
  errorMessage.value = "";

  try {
    report.value = await fetchReportsSummary({
      startDate: startDate.value,
      endDate: endDate.value,
      platform: selectedPlatform.value,
      campaignId: selectedCampaignId.value,
    });
  } catch (err) {
    report.value = null;
    errorMessage.value =
      err instanceof Error ? err.message : "Unable to load reports from your local account folder.";
  } finally {
    loading.value = false;
  }
}

async function handleExport(reportType) {
  if (exportingType.value) return;
  if (startDate.value && endDate.value && endDate.value < startDate.value) {
    exportNotice.value = {
      type: "error",
      message: "End date must not be earlier than start date.",
    };
    return;
  }

  exportingType.value = reportType;
  exportNotice.value = null;

  try {
    const { filename } = await downloadReportCsv(reportType, {
      startDate: startDate.value,
      endDate: endDate.value,
      platform: selectedPlatform.value,
      campaignId: selectedCampaignId.value,
    });
    exportNotice.value = {
      type: "success",
      message: `Exported ${filename} using live report data.`,
    };
  } catch (err) {
    exportNotice.value = {
      type: "error",
      message: err instanceof Error ? err.message : "Failed to export CSV report.",
    };
  } finally {
    exportingType.value = "";
  }
}

function resetFilters() {
  startDate.value = "";
  endDate.value = "";
  selectedPlatform.value = "";
  selectedCampaignId.value = "";
  exportNotice.value = null;
  loadReports();
}

onMounted(() => {
  loadCampaignOptions();
  loadReports();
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
            aria-label="Report start date"
          />
        </label>

        <label class="filter-field">
          <span>End Date</span>
          <input
            v-model="endDate"
            type="date"
            class="input"
            aria-label="Report end date"
          />
        </label>

        <label class="filter-field">
          <span>Platform</span>
          <select
            v-model="selectedPlatform"
            class="select"
            aria-label="Report platform filter"
          >
            <option value="">All Platforms</option>
            <option value="google_ads">Google Ads</option>
            <option value="instagram">Instagram</option>
            <option value="youtube">YouTube</option>
          </select>
        </label>

        <label class="filter-field">
          <span>Campaign</span>
          <select
            v-model="selectedCampaignId"
            class="select"
            aria-label="Report campaign filter"
          >
            <option value="">All Campaigns</option>
            <option
              v-for="c in campaignFilterOptions"
              :key="c.id"
              :value="String(c.id)"
            >
              {{ c.name }}
            </option>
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
          @click="loadReports"
        >
          <RefreshCw :size="15" />
          <span>{{ loading ? "Generating..." : "Generate Report" }}</span>
        </button>
      </div>
    </section>

    <section class="card export-bar">
      <div class="export-info">
        <FileSpreadsheet :size="18" class="export-icon" />
        <div>
          <strong>CSV Exports</strong>
          <p class="panel-sub">
            Downloads RFC-4180 formatted CSV files locally and saves a copy in your account exports folder
          </p>
        </div>
      </div>

      <div class="export-buttons">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="Boolean(exportingType) || loading"
          @click="handleExport('campaigns')"
        >
          <Download :size="15" />
          <span>
            {{ exportingType === "campaigns" ? "Exporting..." : "Campaign Performance CSV" }}
          </span>
        </button>

        <button
          type="button"
          class="btn btn-secondary"
          :disabled="Boolean(exportingType) || loading"
          @click="handleExport('platforms')"
        >
          <Download :size="15" />
          <span>
            {{ exportingType === "platforms" ? "Exporting..." : "Platform Performance CSV" }}
          </span>
        </button>

        <button
          type="button"
          class="btn btn-secondary"
          :disabled="Boolean(exportingType) || loading"
          @click="handleExport('spending')"
        >
          <Download :size="15" />
          <span>
            {{ exportingType === "spending" ? "Exporting..." : "Spending Summary CSV" }}
          </span>
        </button>
      </div>
    </section>

    <div
      v-if="exportNotice"
      class="notice-banner"
      :class="exportNotice.type"
      role="status"
    >
      <CheckCircle2 v-if="exportNotice.type === 'success'" :size="17" />
      <AlertCircle v-else :size="17" />
      <span>{{ exportNotice.message }}</span>
    </div>

    <section v-if="loading" class="card state-box">
      <RefreshCw :size="24" class="spin state-icon" />
      <h3>Compiling advertising reports...</h3>
      <p>Generating campaign, platform, and spending reports locally from your AdPilot folder.</p>
    </section>

    <section v-else-if="errorMessage" class="card state-box error">
      <AlertCircle :size="26" class="state-icon" />
      <h3>Could not load reports</h3>
      <p>{{ errorMessage }}</p>
      <button type="button" class="btn btn-primary" @click="loadReports">
        Retry Request
      </button>
    </section>

    <section v-else-if="report && !hasReports" class="card state-box">
      <FileSpreadsheet :size="26" class="state-icon" />
      <h3>No report data available</h3>
      <p>No campaigns matched the selected filters. Adjust filters or seed sample data.</p>
    </section>

    <template v-else-if="report">
      <DemoNoticeBanner
        v-if="report.includes_simulated_data"
        title="Simulated Advertising Data Included"
        :message="report.data_source_note"
      />

      <section class="kpi-grid">
        <KpiCard
          label="Total Advertising Budget"
          :value="formatCurrency(report.spending_report.total_budget)"
          helper="Filtered campaign allocation"
          :icon="Wallet"
          tone="info"
        />
        <KpiCard
          label="Total Amount Spent"
          :value="formatCurrency(report.spending_report.total_spend)"
          helper="Cumulative recorded spend"
          :icon="DollarSign"
          tone="warning"
        />
        <KpiCard
          label="Remaining Budget"
          :value="formatCurrency(report.spending_report.remaining_budget)"
          helper="Budget minus spend"
          :icon="Wallet"
          tone="success"
        />
        <KpiCard
          label="Budget Utilization"
          :value="formatPercent(report.spending_report.budget_utilization_pct, 1)"
          helper="Spend / Total Budget"
          :icon="Percent"
          tone="primary"
        />
      </section>

      <section class="charts-grid">
        <article class="card panel">
          <div class="panel-header">
            <div>
              <h2>Daily Activity &amp; Spending Trend</h2>
              <p class="panel-sub">Chronological daily clicks and conversions</p>
            </div>
          </div>
          <div v-if="spendingTrendChart.labels.length === 0" class="chart-empty">
            No daily metric records in the selected window.
          </div>
          <PerformanceChart
            v-else
            :labels="spendingTrendChart.labels"
            :clicks="spendingTrendChart.clicks"
            :conversions="spendingTrendChart.conversions"
          />
        </article>

        <article class="card panel">
          <div class="panel-header">
            <div>
              <h2>Spending by Platform</h2>
              <p class="panel-sub">Budget vs. spend across active platforms</p>
            </div>
          </div>
          <div v-if="platformBudgetChart.length === 0" class="chart-empty">
            No platform spending records available.
          </div>
          <BudgetUtilizationChart v-else :items="platformBudgetChart" />
        </article>
      </section>

      <article class="card panel">
        <div class="panel-header">
          <div>
            <h2>Platform Performance Report</h2>
            <p class="panel-sub">Aggregated across stored platform campaigns</p>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Platform</th>
                <th>Campaigns</th>
                <th>Total Budget</th>
                <th>Total Spend</th>
                <th>Impressions</th>
                <th>Clicks</th>
                <th>Conv.</th>
                <th>CTR</th>
                <th>CPC</th>
                <th>CPA</th>
                <th>ROAS</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in report.platform_reports" :key="p.platform_id">
                <td class="cell-strong">{{ p.platform_name }}</td>
                <td>{{ p.campaign_count }}</td>
                <td>{{ formatCurrency(p.total_budget) }}</td>
                <td>{{ formatCurrency(p.total_spend) }}</td>
                <td>{{ formatNumber(p.impressions) }}</td>
                <td>{{ formatNumber(p.clicks) }}</td>
                <td>{{ formatNumber(p.conversions) }}</td>
                <td>{{ formatPercent(p.ctr_pct, 2) }}</td>
                <td>{{ formatOptionalCurrency(p.cpc) }}</td>
                <td>{{ formatOptionalCurrency(p.cpa) }}</td>
                <td>{{ formatRoas(p.roas, p.roas_available) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <article class="card panel">
        <div class="panel-header">
          <div>
            <h2>Campaign Performance Report</h2>
            <p class="panel-sub">Detailed budget, efficiency, and return breakdown per campaign</p>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Campaign</th>
                <th>Platform</th>
                <th>Status</th>
                <th>Total Budget</th>
                <th>Spend</th>
                <th>Remaining</th>
                <th>Impressions</th>
                <th>Clicks</th>
                <th>Conv.</th>
                <th>CTR</th>
                <th>CPC</th>
                <th>CPA</th>
                <th>Conv. Rate</th>
                <th>ROAS</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in report.campaign_reports" :key="c.campaign_id">
                <td class="cell-strong">{{ c.campaign_name }}</td>
                <td>{{ c.platform_name }}</td>
                <td><StatusBadge :value="c.status" /></td>
                <td>{{ formatCurrency(c.total_budget) }}</td>
                <td>{{ formatCurrency(c.spend) }}</td>
                <td>{{ formatCurrency(c.remaining_budget) }}</td>
                <td>{{ formatNumber(c.impressions) }}</td>
                <td>{{ formatNumber(c.clicks) }}</td>
                <td>{{ formatNumber(c.conversions) }}</td>
                <td>{{ formatPercent(c.ctr_pct, 2) }}</td>
                <td>{{ formatOptionalCurrency(c.cpc) }}</td>
                <td>{{ formatOptionalCurrency(c.cpa) }}</td>
                <td>{{ formatPercent(c.conversion_rate_pct, 2) }}</td>
                <td>{{ formatRoas(c.roas, c.roas_available) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <article v-if="report.spending_report.daily_trend.length > 0" class="card panel">
        <div class="panel-header">
          <div>
            <h2>Daily Spending Report</h2>
            <p class="panel-sub">Daily recorded spend and traffic totals</p>
          </div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Spend</th>
                <th>Impressions</th>
                <th>Clicks</th>
                <th>Conversions</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="day in report.spending_report.daily_trend"
                :key="day.recorded_date"
              >
                <td class="cell-strong">{{ formatDateValue(day.recorded_date) }}</td>
                <td>{{ formatCurrency(day.spend) }}</td>
                <td>{{ formatNumber(day.impressions) }}</td>
                <td>{{ formatNumber(day.clicks) }}</td>
                <td>{{ formatNumber(day.conversions) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>
    </template>
  </div>
</template>

<style scoped>
.export-bar {
  padding: 1rem 1.25rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 1rem;
  border-left: 3px solid var(--primary);
}

.export-info {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.export-icon {
  color: var(--primary);
  flex-shrink: 0;
}

.export-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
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

.notice-banner {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.8rem 1rem;
  border-radius: var(--radius-md);
  font-size: 0.875rem;
  font-weight: 500;
}

.notice-banner.success {
  background-color: #f3f4f6;
  color: #166534;
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--success);
}

.notice-banner.error {
  background-color: #f3f4f6;
  color: #b91c1c;
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--danger);
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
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
  background-color: var(--bg-page);
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-md);
  font-size: 0.85rem;
}

.cell-strong {
  font-weight: 600;
}

@media (max-width: 1100px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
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

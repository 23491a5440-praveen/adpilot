<script setup>
import { computed } from "vue";
import { Bar, Doughnut, Line } from "vue-chartjs";
import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
} from "chart.js";
import {
  BarChart3,
  CheckCircle2,
  DollarSign,
  Eye,
  Info,
  MousePointerClick,
  Percent,
  TrendingUp,
  Wallet,
} from "lucide-vue-next";
import { DEMO_SAMPLE_CAMPAIGN } from "../../data/demoData";
import KpiCard from "../common/KpiCard.vue";

ChartJS.register(
  ArcElement,
  BarElement,
  CategoryScale,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip
);

const campaign = DEMO_SAMPLE_CAMPAIGN;
const m = campaign.metrics;
const ts = campaign.timeSeries;

function formatDemoInr(value, decimals = 0) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number(value || 0));
}

function formatDemoNumber(value) {
  return new Intl.NumberFormat("en-US").format(Number(value || 0));
}

const impressionsData = computed(() => ({
  labels: ts.labels,
  datasets: [
    {
      label: "Impressions (DEMO DATA)",
      data: ts.impressions,
      borderColor: "#172554",
      backgroundColor: "#172554",
      pointBackgroundColor: "#FFFFFF",
      pointBorderColor: "#172554",
      pointBorderWidth: 2,
      borderWidth: 2.2,
      tension: 0.28,
      pointRadius: 3.5,
    },
  ],
}));

const clicksData = computed(() => ({
  labels: ts.labels,
  datasets: [
    {
      label: "Clicks (DEMO DATA)",
      data: ts.clicks,
      borderColor: "#2563EB",
      backgroundColor: "#2563EB",
      pointBackgroundColor: "#FFFFFF",
      pointBorderColor: "#2563EB",
      pointBorderWidth: 2,
      borderWidth: 2.2,
      tension: 0.28,
      pointRadius: 3.5,
    },
  ],
}));

const conversionsData = computed(() => ({
  labels: ts.labels,
  datasets: [
    {
      label: "Conversions (DEMO DATA)",
      data: ts.conversions,
      backgroundColor: "#2563EB",
      borderRadius: 6,
      maxBarThickness: 28,
    },
  ],
}));

const budgetData = computed(() => ({
  labels: ["Amount Spent", "Remaining Budget"],
  datasets: [
    {
      data: [m.amountSpent, m.remainingBudget],
      backgroundColor: ["#2563EB", "#172554"],
      borderColor: "#FFFFFF",
      borderWidth: 2,
    },
  ],
}));

const cartesianOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: "#172554",
      titleColor: "#FFFFFF",
      bodyColor: "#F3F4F6",
      padding: 10,
      cornerRadius: 8,
    },
  },
  scales: {
    x: {
      grid: { display: false },
      border: { color: "#E5E7EB" },
      ticks: { color: "#6B7280", font: { size: 11 } },
    },
    y: {
      border: { display: false },
      grid: { color: "#F3F4F6" },
      ticks: { color: "#6B7280", font: { size: 11 } },
    },
  },
};

const doughnutOptions = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: "65%",
  plugins: {
    legend: {
      position: "bottom",
      labels: {
        usePointStyle: true,
        boxWidth: 8,
        padding: 16,
        color: "#111827",
        font: { size: 12, weight: "600" },
      },
    },
    tooltip: {
      backgroundColor: "#172554",
      titleColor: "#FFFFFF",
      bodyColor: "#F3F4F6",
      padding: 10,
      cornerRadius: 8,
    },
  },
};
</script>

<template>
  <section class="demo-section" aria-label="Sample Demo Campaign Preview">
    <!-- Disclosure & Campaign Identity Card -->
    <div class="card demo-header-card">
      <div class="demo-header-top">
        <div class="demo-title-block">
          <div class="demo-badges">
            <span class="demo-badge">{{ campaign.demoBadge }}</span>
            <span class="status-pill">{{ campaign.status }}</span>
            <span class="platform-pill">{{ campaign.platform }}</span>
          </div>
          <h2>{{ campaign.campaignName }}</h2>
        </div>

        <div class="demo-budget-pill tabular-nums">
          <span>{{ formatDemoInr(m.amountSpent) }} spent</span>
          <span class="sep">/</span>
          <strong>{{ formatDemoInr(m.totalBudget) }} budget</strong>
        </div>
      </div>

      <div class="demo-notice">
        <Info :size="16" class="demo-notice-icon" />
        <span>
          Illustrative example campaign only. These figures are simulated demo data to preview AdPilot reporting and are never saved to your database or mixed with real campaigns.
        </span>
      </div>
    </div>

    <!-- Campaign Performance Summary -->
    <div class="demo-group">
      <div class="section-header-row">
        <div>
          <h3 class="section-title">Campaign Performance Summary</h3>
          <p class="section-subtitle">Simulated example metrics for {{ campaign.campaignName }}</p>
        </div>
        <span class="demo-tag">{{ campaign.demoBadge }}</span>
      </div>

      <div class="summary-grid">
        <KpiCard
          label="Total Budget"
          :value="formatDemoInr(m.totalBudget)"
          :helper="`${formatDemoInr(m.remainingBudget)} remaining`"
          :icon="Wallet"
          tone="info"
          emphasis="primary"
        />
        <KpiCard
          label="Amount Spent"
          :value="formatDemoInr(m.amountSpent)"
          :helper="`${m.utilizationPct}% of budget used`"
          :icon="DollarSign"
          tone="primary"
          emphasis="primary"
          :progress-pct="m.utilizationPct"
        />
        <KpiCard
          label="Impressions"
          :value="formatDemoNumber(m.impressions)"
          helper="Demo 7-day reach"
          :icon="Eye"
          tone="info"
          emphasis="primary"
        />
        <KpiCard
          label="Clicks"
          :value="formatDemoNumber(m.clicks)"
          :helper="`CTR: ${m.ctrPct}%`"
          :icon="MousePointerClick"
          tone="primary"
          emphasis="primary"
        />
        <KpiCard
          label="Conversions"
          :value="formatDemoNumber(m.conversions)"
          :helper="`Conversion Rate: ${m.conversionRatePct}%`"
          :icon="CheckCircle2"
          tone="success"
          emphasis="primary"
        />
      </div>

      <div class="efficiency-grid">
        <KpiCard
          label="CTR"
          :value="`${m.ctrPct}%`"
          helper="Clicks / Impressions"
          :icon="Percent"
          tone="primary"
          emphasis="secondary"
        />
        <KpiCard
          label="CPC"
          :value="formatDemoInr(m.cpc, 2)"
          helper="Amount Spent / Clicks"
          :icon="DollarSign"
          tone="info"
          emphasis="secondary"
        />
        <KpiCard
          label="Conversion Rate"
          :value="`${m.conversionRatePct}%`"
          helper="Conversions / Clicks"
          :icon="BarChart3"
          tone="primary"
          emphasis="secondary"
        />
        <KpiCard
          label="ROAS"
          :value="`${m.roas.toFixed(1)}x`"
          helper="Simulated Return on Ad Spend"
          :icon="TrendingUp"
          tone="info"
          emphasis="secondary"
        />
      </div>
    </div>

    <!-- Demo Performance Graphs -->
    <div class="demo-charts-grid">
      <article class="card panel">
        <div class="panel-header">
          <div>
            <h3>Impressions Over Time</h3>
            <p class="panel-sub">Daily simulated ad impressions</p>
          </div>
          <span class="demo-tag">{{ campaign.demoBadge }}</span>
        </div>
        <div class="demo-chart-box">
          <Line :data="impressionsData" :options="cartesianOptions" />
        </div>
      </article>

      <article class="card panel">
        <div class="panel-header">
          <div>
            <h3>Clicks Over Time</h3>
            <p class="panel-sub">Daily simulated link clicks</p>
          </div>
          <span class="demo-tag">{{ campaign.demoBadge }}</span>
        </div>
        <div class="demo-chart-box">
          <Line :data="clicksData" :options="cartesianOptions" />
        </div>
      </article>

      <article class="card panel">
        <div class="panel-header">
          <div>
            <h3>Conversions Over Time</h3>
            <p class="panel-sub">Daily simulated conversions</p>
          </div>
          <span class="demo-tag">{{ campaign.demoBadge }}</span>
        </div>
        <div class="demo-chart-box">
          <Bar :data="conversionsData" :options="cartesianOptions" />
        </div>
      </article>

      <article class="card panel">
        <div class="panel-header">
          <div>
            <h3>Budget Spent vs. Remaining Budget</h3>
            <p class="panel-sub">
              {{ formatDemoInr(m.amountSpent) }} spent • {{ formatDemoInr(m.remainingBudget) }} remaining
            </p>
          </div>
          <span class="demo-tag">{{ campaign.demoBadge }}</span>
        </div>
        <div class="demo-chart-box">
          <Doughnut :data="budgetData" :options="doughnutOptions" />
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.demo-section {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.demo-header-card {
  padding: 1.2rem 1.35rem;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  border-left: 4px solid #2563eb;
}

.demo-header-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
}

.demo-title-block h2 {
  font-size: 1.15rem;
  font-weight: 700;
  color: #111827;
  margin-top: 0.45rem;
}

.demo-badges {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.demo-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.2rem 0.58rem;
  border-radius: 999px;
  background-color: #172554;
  color: #ffffff;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.05em;
}

.status-pill,
.platform-pill {
  display: inline-flex;
  align-items: center;
  padding: 0.2rem 0.58rem;
  border-radius: 999px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  font-size: 0.72rem;
  font-weight: 600;
}

.status-pill {
  color: #2563eb;
}

.platform-pill {
  color: #111827;
}

.demo-budget-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.45rem 0.85rem;
  border-radius: 8px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  font-size: 0.82rem;
  color: #111827;
}

.demo-budget-pill .sep {
  color: #6b7280;
}

.demo-notice {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  padding: 0.7rem 0.9rem;
  border-radius: 8px;
  background-color: #f3f4f6;
  color: #111827;
  font-size: 0.82rem;
  line-height: 1.45;
}

.demo-notice-icon {
  color: #2563eb;
  flex-shrink: 0;
  margin-top: 2px;
}

.demo-group {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.demo-tag {
  display: inline-flex;
  align-items: center;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  color: #172554;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 1rem;
}

.efficiency-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem;
}

.demo-charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.25rem;
}

.demo-chart-box {
  position: relative;
  height: 240px;
  width: 100%;
}

@media (max-width: 1200px) {
  .summary-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .efficiency-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 860px) {
  .demo-charts-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .summary-grid,
  .efficiency-grid {
    grid-template-columns: 1fr;
  }
}
</style>

<script setup>
import { computed, onMounted, ref } from "vue";
import {
  AlertCircle,
  ArrowRight,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  TrendingDown,
  TrendingUp,
  Wallet,
} from "lucide-vue-next";

import {
  fetchCampaignRecommendation,
  fetchOptimizerRecommendations,
} from "../api/optimizer";
import DemoNoticeBanner from "../components/common/DemoNoticeBanner.vue";
import KpiCard from "../components/common/KpiCard.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { formatCurrency, formatPercent } from "../utils/formatters";

const startDate = ref("");
const endDate = ref("");
const selectedPlatform = ref("");
const selectedCampaignId = ref("");

const loading = ref(false);
const inspecting = ref(false);
const errorMessage = ref("");

const recommendations = ref([]);
const allocationSummary = ref(null);
const inspectedRecommendation = ref(null);

const actionLabelMap = {
  increase: "Increase Budget",
  decrease: "Reduce Budget",
  maintain: "Maintain Budget",
  insufficient_data: "Insufficient Data",
};

const actionToneMap = {
  increase: "active",
  decrease: "warning",
  maintain: "completed",
  insufficient_data: "draft",
};

const hasData = computed(() => recommendations.value.length > 0);

function formatDelta(diff) {
  const num = Number(diff || 0);
  if (num > 0) return `+${formatCurrency(num)}`;
  if (num < 0) return `-${formatCurrency(Math.abs(num))}`;
  return formatCurrency(0);
}

async function loadOptimizer() {
  if (startDate.value && endDate.value && endDate.value < startDate.value) {
    errorMessage.value = "End date must not be earlier than start date.";
    return;
  }

  loading.value = true;
  errorMessage.value = "";

  try {
    const res = await fetchOptimizerRecommendations({
      startDate: startDate.value,
      endDate: endDate.value,
      platform: selectedPlatform.value,
    });
    recommendations.value = res.recommendations || [];
    allocationSummary.value = res.allocation_summary || null;

    if (recommendations.value.length > 0) {
      const stillExists = recommendations.value.find(
        (r) => String(r.campaign_id) === String(selectedCampaignId.value)
      );
      const target = stillExists || recommendations.value[0];
      selectedCampaignId.value = String(target.campaign_id);
      inspectedRecommendation.value = target;
    } else {
      selectedCampaignId.value = "";
      inspectedRecommendation.value = null;
    }
  } catch (err) {
    recommendations.value = [];
    allocationSummary.value = null;
    inspectedRecommendation.value = null;
    errorMessage.value =
      err instanceof Error
        ? err.message
        : "Unable to load budget optimization recommendations.";
  } finally {
    loading.value = false;
  }
}

async function inspectCampaign(campaignId) {
  if (!campaignId) return;
  selectedCampaignId.value = String(campaignId);
  inspecting.value = true;

  try {
    inspectedRecommendation.value = await fetchCampaignRecommendation(campaignId, {
      startDate: startDate.value,
      endDate: endDate.value,
    });
  } catch (err) {
    const fallback = recommendations.value.find(
      (r) => String(r.campaign_id) === String(campaignId)
    );
    if (fallback) {
      inspectedRecommendation.value = fallback;
    } else {
      errorMessage.value =
        err instanceof Error ? err.message : "Failed to inspect campaign recommendation.";
    }
  } finally {
    inspecting.value = false;
  }
}

function resetFilters() {
  startDate.value = "";
  endDate.value = "";
  selectedPlatform.value = "";
  loadOptimizer();
}

onMounted(() => {
  loadOptimizer();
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
            aria-label="Optimizer start date"
          />
        </label>

        <label class="filter-field">
          <span>End Date</span>
          <input
            v-model="endDate"
            type="date"
            class="input"
            aria-label="Optimizer end date"
          />
        </label>

        <label class="filter-field">
          <span>Platform</span>
          <select
            v-model="selectedPlatform"
            class="select"
            aria-label="Optimizer platform filter"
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
          @click="loadOptimizer"
        >
          <RefreshCw :size="15" />
          <span>{{ loading ? "Analyzing..." : "Run Analysis" }}</span>
        </button>
      </div>
    </section>

    <section v-if="loading" class="card state-box">
      <RefreshCw :size="24" class="spin state-icon" />
      <h3>Analyzing campaign efficiency...</h3>
      <p>Computing performance scores from recorded metrics without altering budgets.</p>
    </section>

    <section v-else-if="errorMessage" class="card state-box error">
      <AlertCircle :size="26" class="state-icon" />
      <h3>Could not load budget recommendations</h3>
      <p>{{ errorMessage }}</p>
      <button type="button" class="btn btn-primary" @click="loadOptimizer">
        Retry Analysis
      </button>
    </section>

    <section v-else-if="!hasData" class="card state-box">
      <SlidersHorizontal :size="26" class="state-icon" />
      <h3>No campaigns available for optimization</h3>
      <p>Create campaigns or adjust filters to review budget reallocation recommendations.</p>
    </section>

    <template v-else-if="allocationSummary">
      <div class="safety-banner" role="note">
        <ShieldCheck :size="18" class="safety-icon" />
        <div>
          <strong>Advisory Recommendations Only:</strong>
          <span> {{ allocationSummary.safety_notice }}</span>
        </div>
      </div>

      <DemoNoticeBanner
        v-if="allocationSummary.includes_simulated_data"
        title="Simulated Metrics Notice"
        :message="allocationSummary.data_source_note"
      />

      <section class="kpi-grid">
        <KpiCard
          label="Total Current Budget"
          :value="formatCurrency(allocationSummary.total_current_budget)"
          :helper="`${allocationSummary.total_campaigns} campaigns analyzed`"
          :icon="Wallet"
          tone="info"
        />
        <KpiCard
          label="Total Suggested Budget"
          :value="formatCurrency(allocationSummary.total_suggested_budget)"
          :helper="allocationSummary.within_total_budget_cap ? 'Within total budget cap' : 'Cap check'"
          :icon="SlidersHorizontal"
          tone="primary"
        />
        <KpiCard
          label="Reallocation Pool"
          :value="formatCurrency(allocationSummary.reallocation_pool)"
          :helper="`Net change: ${formatDelta(allocationSummary.net_budget_difference)}`"
          :icon="TrendingUp"
          tone="success"
        />
        <KpiCard
          label="Increase / Decrease"
          :value="`${allocationSummary.campaigns_to_increase} / ${allocationSummary.campaigns_to_decrease}`"
          :helper="`${allocationSummary.campaigns_to_maintain} maintain · ${allocationSummary.campaigns_insufficient_data} no data`"
          :icon="TrendingDown"
          tone="warning"
        />
      </section>

      <article v-if="inspectedRecommendation" class="card inspector-card">
        <div class="inspector-header">
          <div>
            <h2>Campaign Recommendation Inspector</h2>
            <p class="panel-sub">
              Select any campaign to inspect its score breakdown and budget allocation rationale
            </p>
          </div>

          <select
            :value="selectedCampaignId"
            class="select inspector-select"
            aria-label="Select campaign to inspect"
            :disabled="inspecting"
            @change="inspectCampaign($event.target.value)"
          >
            <option
              v-for="rec in recommendations"
              :key="rec.campaign_id"
              :value="String(rec.campaign_id)"
            >
              {{ rec.campaign_name }} ({{ rec.platform_name }})
            </option>
          </select>
        </div>

        <div class="inspector-body">
          <div class="inspector-top">
            <div>
              <h3>{{ inspectedRecommendation.campaign_name }}</h3>
              <span class="panel-sub">
                {{ inspectedRecommendation.platform_name }} · Status:
                {{ inspectedRecommendation.campaign_status }}
              </span>
            </div>
            <div class="inspector-badges">
              <span class="score-pill">
                Score:
                {{
                  inspectedRecommendation.performance_score !== null
                    ? `${inspectedRecommendation.performance_score}/100`
                    : "N/A"
                }}
              </span>
              <StatusBadge :value="actionToneMap[inspectedRecommendation.action]" />
            </div>
          </div>

          <p class="explanation-box">{{ inspectedRecommendation.explanation }}</p>

          <div class="budget-compare">
            <div>
              <span class="b-label">Current Budget ({{ formatPercent(inspectedRecommendation.current_allocation_pct, 1) }})</span>
              <div class="b-value">{{ formatCurrency(inspectedRecommendation.current_budget) }}</div>
            </div>
            <ArrowRight :size="18" class="arrow" />
            <div>
              <span class="b-label">Suggested Budget ({{ formatPercent(inspectedRecommendation.expected_allocation_pct, 1) }})</span>
              <div class="b-value primary">
                {{ formatCurrency(inspectedRecommendation.suggested_budget) }}
              </div>
            </div>
            <div>
              <span class="b-label">Difference</span>
              <div class="b-value">{{ formatDelta(inspectedRecommendation.budget_difference) }}</div>
            </div>
            <div>
              <span class="b-label">ROAS / CPA</span>
              <div class="b-value small">
                {{
                  inspectedRecommendation.roas_available
                    ? `${Number(inspectedRecommendation.roas).toFixed(2)}x`
                    : "ROAS N/A"
                }}
                ·
                {{
                  inspectedRecommendation.cpa !== null
                    ? formatCurrency(inspectedRecommendation.cpa)
                    : "CPA —"
                }}
              </div>
            </div>
          </div>
        </div>
      </article>

      <article class="card panel">
        <div class="panel-header">
          <div>
            <h2>All Campaign Budget Recommendations</h2>
            <p class="panel-sub">
              Recommendations are based solely on available recorded performance metrics
            </p>
          </div>
        </div>

        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Campaign</th>
                <th>Platform</th>
                <th>Score</th>
                <th>Recommendation</th>
                <th>Current Budget</th>
                <th>Suggested Budget</th>
                <th>Difference</th>
                <th>Expected Share</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="rec in recommendations"
                :key="rec.campaign_id"
                :class="{ 'selected-row': String(rec.campaign_id) === String(selectedCampaignId) }"
              >
                <td class="cell-strong">{{ rec.campaign_name }}</td>
                <td>{{ rec.platform_name }}</td>
                <td>
                  {{ rec.performance_score !== null ? `${rec.performance_score}/100` : "—" }}
                </td>
                <td>
                  <StatusBadge :value="actionToneMap[rec.action]" />
                  <span class="action-text">{{ actionLabelMap[rec.action] }}</span>
                </td>
                <td>{{ formatCurrency(rec.current_budget) }}</td>
                <td class="cell-strong">{{ formatCurrency(rec.suggested_budget) }}</td>
                <td
                  :class="{
                    'delta-pos': Number(rec.budget_difference) > 0,
                    'delta-neg': Number(rec.budget_difference) < 0,
                  }"
                >
                  {{ formatDelta(rec.budget_difference) }}
                </td>
                <td>{{ formatPercent(rec.expected_allocation_pct, 1) }}</td>
                <td>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    @click="inspectCampaign(rec.campaign_id)"
                  >
                    Inspect
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>
    </template>
  </div>
</template>

<style scoped>
.safety-banner {
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  padding: 0.85rem 1rem;
  border-radius: var(--radius-md);
  background-color: #f3f4f6;
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--primary);
  color: var(--text-primary);
  font-size: 0.845rem;
  line-height: 1.45;
}

.safety-icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--primary);
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem;
}

.inspector-card {
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.inspector-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 0.85rem;
}

.inspector-header h2 {
  font-size: 0.98rem;
  font-weight: 700;
  color: var(--text-primary);
}

.inspector-select {
  min-width: 260px;
}

.inspector-body {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.inspector-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.inspector-top h3 {
  font-size: 1.05rem;
  font-weight: 700;
}

.inspector-badges {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.score-pill {
  background-color: var(--primary-soft);
  color: var(--primary);
  font-size: 0.78rem;
  font-weight: 700;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
}

.explanation-box {
  background-color: var(--bg-page);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 0.85rem 1rem;
  font-size: 0.875rem;
  color: var(--text-secondary);
}

.budget-compare {
  display: grid;
  grid-template-columns: 1fr auto 1fr 1fr 1fr;
  align-items: center;
  gap: 1rem;
  background-color: var(--bg-subtle);
  border-radius: var(--radius-md);
  padding: 0.9rem 1rem;
}

.b-label {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.b-value {
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--text-primary);
}

.b-value.primary {
  color: var(--primary);
}

.b-value.small {
  font-size: 0.92rem;
}

.arrow {
  color: var(--text-muted);
}

.selected-row {
  background-color: #f3f4f6;
}

.cell-strong {
  font-weight: 600;
}

.action-text {
  margin-left: 0.45rem;
  font-size: 0.8rem;
  color: var(--text-secondary);
}

.delta-pos {
  color: var(--success);
  font-weight: 600;
}

.delta-neg {
  color: var(--warning);
  font-weight: 600;
}

@media (max-width: 1100px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .budget-compare {
    grid-template-columns: 1fr 1fr;
  }

  .arrow {
    display: none;
  }
}

@media (max-width: 640px) {
  .kpi-grid,
  .budget-compare {
    grid-template-columns: 1fr;
  }
}
</style>

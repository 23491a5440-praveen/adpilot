<script setup>
import { computed, onMounted, ref } from "vue";
import { AlertCircle, Bell, Check, CheckCircle2, RefreshCw } from "lucide-vue-next";

import { evaluateAlerts, fetchAlerts, markAlertRead } from "../api/alerts";
import { listCampaigns } from "../api/campaigns";
import DemoNoticeBanner from "../components/common/DemoNoticeBanner.vue";
import StatusBadge from "../components/common/StatusBadge.vue";

const alerts = ref([]);
const campaigns = ref([]);
const totalAlerts = ref(0);
const unreadCount = ref(0);
const includesSimulated = ref(false);
const dataSourceNote = ref("");

const selectedSeverity = ref("");
const selectedCampaignId = ref("");
const selectedReadState = ref("");

const loading = ref(false);
const evaluating = ref(false);
const updatingAlertId = ref(null);
const errorMessage = ref("");

const campaignOptions = computed(() => {
  if (campaigns.value.length > 0) return campaigns.value;
  const map = new Map();
  for (const a of alerts.value) {
    if (!map.has(a.campaign_id)) {
      map.set(a.campaign_id, { id: a.campaign_id, name: a.campaign_name });
    }
  }
  return Array.from(map.values());
});

function formatAlertDate(isoString) {
  if (!isoString) return "";
  const dt = new Date(isoString);
  return Number.isNaN(dt.getTime()) ? isoString : dt.toLocaleString();
}

async function loadCampaignFilterOptions() {
  try {
    const res = await listCampaigns({ page: 1, pageSize: 100 });
    campaigns.value = res.items || [];
  } catch {
    campaigns.value = [];
  }
}

async function loadAlerts() {
  loading.value = true;
  errorMessage.value = "";

  try {
    const res = await fetchAlerts({
      severity: selectedSeverity.value,
      campaignId: selectedCampaignId.value,
      isRead: selectedReadState.value,
      evaluate: true,
    });
    alerts.value = res.alerts || [];
    totalAlerts.value = res.total ?? alerts.value.length;
    unreadCount.value = res.unread_count ?? 0;
    includesSimulated.value = Boolean(res.includes_simulated_data);
    dataSourceNote.value = res.data_source_note || "";
  } catch (err) {
    alerts.value = [];
    errorMessage.value =
      err instanceof Error ? err.message : "Unable to load alerts from your local account folder.";
  } finally {
    loading.value = false;
  }
}

async function handleRunEvaluation() {
  if (evaluating.value) return;
  evaluating.value = true;
  errorMessage.value = "";

  try {
    await evaluateAlerts();
    await loadAlerts();
  } catch (err) {
    errorMessage.value =
      err instanceof Error ? err.message : "Failed to evaluate alert rules.";
  } finally {
    evaluating.value = false;
  }
}

async function handleToggleRead(alert) {
  if (updatingAlertId.value !== null) return;
  updatingAlertId.value = alert.id;

  try {
    const updated = await markAlertRead(alert.id, !alert.is_read);
    const idx = alerts.value.findIndex((a) => a.id === alert.id);
    if (idx !== -1) {
      alerts.value[idx] = updated;
    }
    unreadCount.value = Math.max(
      0,
      unreadCount.value + (updated.is_read ? -1 : 1)
    );
  } catch (err) {
    errorMessage.value =
      err instanceof Error ? err.message : "Failed to update alert status.";
  } finally {
    updatingAlertId.value = null;
  }
}

function resetFilters() {
  selectedSeverity.value = "";
  selectedCampaignId.value = "";
  selectedReadState.value = "";
  loadAlerts();
}

onMounted(() => {
  loadCampaignFilterOptions();
  loadAlerts();
});
</script>

<template>
  <div class="page-stack">
    <section class="card toolbar">
      <div class="filters">
        <select
          v-model="selectedSeverity"
          class="select"
          aria-label="Filter by severity"
          @change="loadAlerts"
        >
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="warning">Warning</option>
          <option value="info">Informational</option>
        </select>

        <select
          v-model="selectedCampaignId"
          class="select"
          aria-label="Filter by campaign"
          @change="loadAlerts"
        >
          <option value="">All Campaigns</option>
          <option
            v-for="camp in campaignOptions"
            :key="camp.id"
            :value="String(camp.id)"
          >
            {{ camp.name }}
          </option>
        </select>

        <select
          v-model="selectedReadState"
          class="select"
          aria-label="Filter by read status"
          @change="loadAlerts"
        >
          <option value="">All Statuses</option>
          <option value="false">Unread Only</option>
          <option value="true">Read Only</option>
        </select>
      </div>

      <div class="actions">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading || evaluating"
          @click="resetFilters"
        >
          Reset
        </button>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="loading || evaluating"
          @click="handleRunEvaluation"
        >
          <RefreshCw :size="15" />
          <span>{{ evaluating ? "Scanning..." : "Evaluate Rules" }}</span>
        </button>
      </div>
    </section>

    <DemoNoticeBanner
      v-if="includesSimulated"
      title="Simulated Metrics Notice"
      :message="dataSourceNote"
    />

    <section v-if="loading" class="card state-box">
      <RefreshCw :size="24" class="spin state-icon" />
      <h3>Checking campaign alerts...</h3>
      <p>Evaluating smart alert rules locally against your campaign folders.</p>
    </section>

    <section v-else-if="errorMessage" class="card state-box error">
      <AlertCircle :size="26" class="state-icon" />
      <h3>Could not load alerts</h3>
      <p>{{ errorMessage }}</p>
      <button type="button" class="btn btn-primary" @click="loadAlerts">
        Retry Request
      </button>
    </section>

    <section v-else-if="alerts.length === 0" class="card state-box">
      <CheckCircle2 :size="26" class="state-icon ok" />
      <h3>No alerts found</h3>
      <p>
        All monitored campaigns are within configured thresholds for the selected filters.
      </p>
    </section>

    <section v-else class="card alerts-card">
      <div class="alerts-header">
        <div>
          <h2>Campaign Alert Feed</h2>
          <p class="sub">
            {{ totalAlerts }} matching alert(s) · {{ unreadCount }} unread across workspace
          </p>
        </div>
      </div>

      <div class="alert-list">
        <article
          v-for="alert in alerts"
          :key="alert.id"
          class="alert-row"
          :class="{ unread: !alert.is_read }"
        >
          <div class="alert-icon" :class="alert.severity">
            <Bell :size="18" />
          </div>

          <div class="alert-body">
            <div class="alert-top">
              <div class="alert-badges">
                <StatusBadge :value="alert.severity" />
                <span class="alert-title">{{ alert.title }}</span>
                <span v-if="!alert.is_read" class="unread-pill">Unread</span>
              </div>
              <span class="alert-time">{{ formatAlertDate(alert.created_at) }}</span>
            </div>

            <div class="alert-meta">
              <strong>{{ alert.campaign_name }}</strong>
              <span>· {{ alert.platform_name }}</span>
            </div>

            <p>{{ alert.description }}</p>
          </div>

          <div class="alert-actions">
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              :disabled="updatingAlertId !== null"
              @click="handleToggleRead(alert)"
            >
              <Check :size="14" />
              <span>{{ alert.is_read ? "Mark Unread" : "Mark Read" }}</span>
            </button>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.toolbar {
  padding: 1rem 1.25rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.9rem;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.actions {
  display: flex;
  gap: 0.65rem;
}

.alerts-card {
  padding: 1.25rem;
}

.alerts-header {
  padding-bottom: 1rem;
  border-bottom: 1px solid var(--border-color);
}

.alerts-header h2 {
  font-size: 1rem;
  font-weight: 700;
}

.sub {
  font-size: 0.8rem;
  color: var(--text-muted);
}

.alert-list {
  display: flex;
  flex-direction: column;
}

.alert-row {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  padding: 1rem 0.75rem;
  border-bottom: 1px solid var(--border-color);
  transition: background-color var(--transition-fast);
}

.alert-row.unread {
  background-color: #f3f4f6;
  border-left: 3px solid var(--primary);
}

.alert-row:last-child {
  border-bottom: none;
  padding-bottom: 0.25rem;
}

.alert-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background-color: var(--bg-subtle);
  color: var(--text-secondary);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.alert-icon.critical {
  background-color: var(--danger-soft);
  color: var(--danger);
}

.alert-icon.warning {
  background-color: var(--warning-soft);
  color: var(--warning);
}

.alert-icon.info {
  background-color: var(--info-soft);
  color: var(--info);
}

.alert-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  min-width: 0;
}

.alert-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.alert-badges {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.alert-title {
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--text-primary);
}

.unread-pill {
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--primary);
  background-color: var(--primary-soft);
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
}

.alert-time {
  font-size: 0.78rem;
  color: var(--text-muted);
}

.alert-meta {
  font-size: 0.84rem;
  color: var(--text-secondary);
  display: flex;
  gap: 0.35rem;
  flex-wrap: wrap;
}

.alert-body p {
  font-size: 0.86rem;
  color: var(--text-secondary);
}

.alert-actions {
  flex-shrink: 0;
}

.state-icon.ok {
  color: var(--success);
}

@media (max-width: 720px) {
  .alert-row {
    flex-direction: column;
  }

  .alert-actions {
    align-self: flex-end;
  }
}
</style>

<script setup>
import { getCurrentInstance, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import {
  AlertCircle,
  BarChart2,
  CheckCircle2,
  Download,
  Megaphone,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  X,
} from "lucide-vue-next";

import { downloadCampaignBackup } from "../api/backup";
import { getCampaign, listCampaigns } from "../api/campaigns";
import CampaignFormModal from "../components/campaigns/CampaignFormModal.vue";
import CampaignMetricModal from "../components/campaigns/CampaignMetricModal.vue";
import DeleteConfirmModal from "../components/campaigns/DeleteConfirmModal.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { formatCurrency } from "../utils/formatters";

const campaigns = ref([]);
const pagination = ref({
  total: 0,
  page: 1,
  page_size: 10,
  total_pages: 0,
  has_next: false,
  has_prev: false,
});

const searchQuery = ref("");
const selectedStatus = ref("");
const selectedPlatform = ref("");
const currentPage = ref(1);

const hasRouter = Boolean(
  getCurrentInstance()?.appContext?.config?.globalProperties?.$router
);
const route = hasRouter ? useRoute() : null;
if (typeof route?.query?.search === "string") {
  searchQuery.value = route.query.search;
}

const loading = ref(false);
const loadingEditId = ref(null);
const errorMessage = ref("");

const formModalOpen = ref(false);
const editingCampaign = ref(null);
const deleteModalOpen = ref(false);
const deletingCampaign = ref(null);
const metricModalOpen = ref(false);
const metricCampaign = ref(null);
const backupModalOpen = ref(false);
const backupTargetCampaign = ref(null);
const campaignBackupPassword = ref("");
const campaignBackupError = ref("");
const exportingBackup = ref(false);

const notice = ref(null);
let noticeTimer = null;
let searchTimeout = null;

function showNotice(type, message) {
  clearTimeout(noticeTimer);
  notice.value = { type, message };
  if (type === "success") {
    noticeTimer = setTimeout(() => {
      notice.value = null;
    }, 5000);
  }
}

function dismissNotice() {
  clearTimeout(noticeTimer);
  notice.value = null;
}

async function loadCampaigns() {
  loading.value = true;
  errorMessage.value = "";

  try {
    const response = await listCampaigns({
      page: currentPage.value,
      pageSize: 10,
      platform: selectedPlatform.value,
      status: selectedStatus.value,
      search: searchQuery.value,
    });
    campaigns.value = response.items || [];
    pagination.value = response.pagination || pagination.value;
  } catch (err) {
    campaigns.value = [];
    errorMessage.value =
      err instanceof Error
        ? err.message
        : "Unable to load campaigns from your local account folder.";
  } finally {
    loading.value = false;
  }
}

function handleFilterChange() {
  currentPage.value = 1;
  loadCampaigns();
}

function clearFilters() {
  searchQuery.value = "";
  selectedStatus.value = "";
  selectedPlatform.value = "";
  currentPage.value = 1;
  clearTimeout(searchTimeout);
  loadCampaigns();
}

watch(searchQuery, () => {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => {
    currentPage.value = 1;
    loadCampaigns();
  }, 300);
});

if (route) {
  watch(
    () => route.query?.search,
    (nextSearch) => {
      const normalized = typeof nextSearch === "string" ? nextSearch : "";
      if (normalized !== searchQuery.value) {
        searchQuery.value = normalized;
      }
    }
  );
}

function goToPage(page) {
  currentPage.value = page;
  loadCampaigns();
}

function openCreateModal() {
  editingCampaign.value = null;
  formModalOpen.value = true;
}

async function openEditModal(campaign) {
  if (loadingEditId.value !== null) return;
  loadingEditId.value = campaign.id;

  try {
    const freshCampaign = await getCampaign(campaign.id);
    editingCampaign.value = freshCampaign;
    formModalOpen.value = true;
  } catch (err) {
    const msg =
      err instanceof Error
        ? err.message
        : `Unable to fetch campaign #${campaign.id}.`;
    showNotice("error", msg);
    await loadCampaigns();
  } finally {
    loadingEditId.value = null;
  }
}

function openDeleteModal(campaign) {
  deletingCampaign.value = campaign;
  deleteModalOpen.value = true;
}

function openMetricModal(campaign) {
  metricCampaign.value = campaign;
  metricModalOpen.value = true;
}

function handleMetricSaved({ campaign }) {
  showNotice("success", `Recorded daily metric locally for "${campaign.name}".`);
  loadCampaigns();
}

function handleExportCampaignBackup(campaign) {
  backupTargetCampaign.value = campaign;
  campaignBackupPassword.value = "";
  campaignBackupError.value = "";
  backupModalOpen.value = true;
}

async function confirmExportCampaignBackup() {
  if (exportingBackup.value || !backupTargetCampaign.value) return;
  if (!campaignBackupPassword.value || campaignBackupPassword.value.length < 8) {
    campaignBackupError.value = "Backup password must be at least 8 characters long.";
    return;
  }
  exportingBackup.value = true;
  campaignBackupError.value = "";
  try {
    const res = await downloadCampaignBackup(
      backupTargetCampaign.value.id,
      campaignBackupPassword.value
    );
    backupModalOpen.value = false;
    campaignBackupPassword.value = "";
    showNotice("success", `Exported encrypted campaign backup '${res.filename}' locally.`);
  } catch (err) {
    campaignBackupError.value = err?.message || "Failed to export encrypted campaign backup.";
  } finally {
    exportingBackup.value = false;
  }
}

function handleCampaignSaved({ mode, campaign }) {
  if (mode === "create") {
    currentPage.value = 1;
    showNotice("success", `Campaign "${campaign.name}" created successfully.`);
  } else {
    showNotice("success", `Campaign "${campaign.name}" updated successfully.`);
  }
  loadCampaigns();
}

function handleCampaignDeleted(campaign) {
  if (campaigns.value.length <= 1 && currentPage.value > 1) {
    currentPage.value -= 1;
  }
  showNotice("success", `Campaign "${campaign.name}" deleted.`);
  loadCampaigns();
}

onMounted(() => {
  loadCampaigns();
});

onBeforeUnmount(() => {
  clearTimeout(noticeTimer);
  clearTimeout(searchTimeout);
});
</script>

<template>
  <div class="page-stack">
    <div
      v-if="notice"
      class="notice-banner"
      :class="notice.type"
      role="status"
    >
      <div class="notice-content">
        <CheckCircle2 v-if="notice.type === 'success'" :size="18" />
        <AlertCircle v-else :size="18" />
        <span>{{ notice.message }}</span>
      </div>
      <button
        type="button"
        class="notice-close"
        aria-label="Dismiss notification"
        @click="dismissNotice"
      >
        <X :size="16" />
      </button>
    </div>

    <section class="card toolbar">
      <div class="filters">
        <div class="search-field">
          <Search :size="16" class="search-icon" />
          <input
            v-model="searchQuery"
            type="search"
            class="input search-input"
            placeholder="Search campaigns by name..."
            aria-label="Search campaigns by name"
          />
        </div>

        <select
          v-model="selectedStatus"
          class="select"
          aria-label="Filter by status"
          @change="handleFilterChange"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="paused">Paused</option>
          <option value="completed">Completed</option>
          <option value="draft">Draft</option>
        </select>

        <select
          v-model="selectedPlatform"
          class="select"
          aria-label="Filter by platform"
          @change="handleFilterChange"
        >
          <option value="">All Platforms</option>
          <option value="google_ads">Google Ads</option>
          <option value="instagram">Instagram</option>
          <option value="youtube">YouTube</option>
        </select>
      </div>

      <div class="actions">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          @click="loadCampaigns"
        >
          <RefreshCw :size="15" />
          <span>Refresh</span>
        </button>

        <button
          type="button"
          class="btn btn-primary"
          :disabled="loading"
          @click="openCreateModal"
        >
          <Plus :size="16" />
          <span>Create Campaign</span>
        </button>
      </div>
    </section>

    <section class="card table-card">
      <div v-if="loading" class="state-box">
        <RefreshCw :size="24" class="spin state-icon" />
        <h3>Loading campaigns...</h3>
        <p>Reading campaign folders from your local account directory.</p>
        <div class="skeleton-grid" aria-hidden="true">
          <div class="skeleton-block skeleton-card" />
          <div class="skeleton-block skeleton-card" />
          <div class="skeleton-block skeleton-card" />
        </div>
      </div>

      <div v-else-if="errorMessage" class="state-box error">
        <AlertCircle :size="26" class="state-icon" />
        <h3>Could not load campaigns</h3>
        <p>{{ errorMessage }}</p>
        <p class="state-hint">
          Check your connected AdPilot folder permission or sign in again to unlock local files.
        </p>
        <button type="button" class="btn btn-primary" @click="loadCampaigns">
          Retry Request
        </button>
      </div>

      <div v-else-if="campaigns.length === 0" class="state-box">
        <Megaphone :size="26" class="state-icon" />
        <h3>No campaigns found</h3>
        <p>
          Try adjusting your search or filter criteria, or create a new campaign.
        </p>
        <div class="empty-actions">
          <button
            v-if="searchQuery || selectedStatus || selectedPlatform"
            type="button"
            class="btn btn-secondary"
            @click="clearFilters"
          >
            Clear Filters
          </button>
          <button type="button" class="btn btn-primary" @click="openCreateModal">
            <Plus :size="16" />
            <span>Create Campaign</span>
          </button>
        </div>
      </div>

      <template v-else>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Campaign Name</th>
                <th>Platform</th>
                <th>Objective</th>
                <th>Status</th>
                <th>Total Budget</th>
                <th>Daily Budget</th>
                <th>Schedule</th>
                <th class="actions-col">Actions</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="campaign in campaigns" :key="campaign.id">
                <td class="muted-cell">#{{ campaign.id }}</td>
                <td class="cell-strong">{{ campaign.name }}</td>
                <td>{{ campaign.platform?.name || "Unknown" }}</td>
                <td class="capitalize">{{ campaign.objective }}</td>
                <td><StatusBadge :value="campaign.status" /></td>
                <td>{{ formatCurrency(campaign.total_budget) }}</td>
                <td>{{ formatCurrency(campaign.daily_budget) }}</td>
                <td class="muted-cell">
                  {{ campaign.start_date }} → {{ campaign.end_date }}
                </td>
                <td class="actions-col">
                  <div class="row-actions">
                    <button
                      type="button"
                      class="icon-action"
                      :aria-label="`Record metric for ${campaign.name}`"
                      title="Record daily metric"
                      :disabled="loadingEditId !== null"
                      @click="openMetricModal(campaign)"
                    >
                      <BarChart2 :size="15" />
                    </button>
                    <button
                      type="button"
                      class="icon-action"
                      :aria-label="`Export backup for ${campaign.name}`"
                      title="Export campaign backup"
                      :disabled="loadingEditId !== null"
                      @click="handleExportCampaignBackup(campaign)"
                    >
                      <Download :size="15" />
                    </button>
                    <button
                      type="button"
                      class="icon-action"
                      :aria-label="`Edit ${campaign.name}`"
                      title="Edit campaign"
                      :disabled="loadingEditId !== null"
                      @click="openEditModal(campaign)"
                    >
                      <Pencil :size="15" />
                    </button>
                    <button
                      type="button"
                      class="icon-action danger"
                      :aria-label="`Delete ${campaign.name}`"
                      title="Delete campaign"
                      :disabled="loadingEditId !== null"
                      @click="openDeleteModal(campaign)"
                    >
                      <Trash2 :size="15" />
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="pagination-bar">
          <span class="pagination-info">
            Showing page {{ pagination.page }} of {{ Math.max(pagination.total_pages, 1) }}
            ({{ pagination.total }} total campaigns)
          </span>

          <div class="pagination-controls">
            <button
              type="button"
              class="btn btn-secondary"
              :disabled="!pagination.has_prev || loading"
              @click="goToPage(pagination.page - 1)"
            >
              Previous
            </button>
            <button
              type="button"
              class="btn btn-secondary"
              :disabled="!pagination.has_next || loading"
              @click="goToPage(pagination.page + 1)"
            >
              Next
            </button>
          </div>
        </footer>
      </template>
    </section>

    <CampaignFormModal
      :open="formModalOpen"
      :campaign="editingCampaign"
      @close="formModalOpen = false"
      @saved="handleCampaignSaved"
    />

    <DeleteConfirmModal
      :open="deleteModalOpen"
      :campaign="deletingCampaign"
      @close="deleteModalOpen = false"
      @deleted="handleCampaignDeleted"
    />

    <CampaignMetricModal
      :open="metricModalOpen"
      :campaign="metricCampaign"
      @close="metricModalOpen = false"
      @saved="handleMetricSaved"
    />

    <div
      v-if="backupModalOpen"
      class="modal-backdrop"
      @click.self="!exportingBackup && (backupModalOpen = false)"
    >
      <div class="modal-card card backup-modal" role="dialog" aria-modal="true">
        <div class="backup-modal-head">
          <div>
            <h2>Export Encrypted Campaign Backup</h2>
            <p class="muted-cell">
              Encrypts <strong>{{ backupTargetCampaign?.name }}</strong> with AES-256-GCM
            </p>
          </div>
          <button
            type="button"
            class="icon-action"
            aria-label="Close backup modal"
            :disabled="exportingBackup"
            @click="backupModalOpen = false"
          >
            <X :size="16" />
          </button>
        </div>

        <form class="backup-modal-form" @submit.prevent="confirmExportCampaignBackup">
          <div v-if="campaignBackupError" class="notice-banner error">
            <span>{{ campaignBackupError }}</span>
          </div>
          <label class="backup-field">
            <span>Backup Encryption Password (min 8 chars)</span>
            <input
              v-model="campaignBackupPassword"
              type="password"
              class="input"
              placeholder="Enter password to encrypt backup"
              autocomplete="new-password"
              required
            />
          </label>
          <div class="backup-modal-actions">
            <button
              type="button"
              class="btn btn-secondary"
              :disabled="exportingBackup"
              @click="backupModalOpen = false"
            >
              Cancel
            </button>
            <button type="submit" class="btn btn-primary" :disabled="exportingBackup">
              {{ exportingBackup ? "Encrypting..." : "Export Encrypted Backup" }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.notice-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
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

.notice-content {
  display: flex;
  align-items: center;
  gap: 0.55rem;
}

.notice-close {
  background: transparent;
  border: none;
  color: inherit;
  cursor: pointer;
  display: grid;
  place-items: center;
  padding: 0.2rem;
}

.filters {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  flex: 1;
}

.search-field {
  position: relative;
  min-width: 220px;
  flex: 1;
  max-width: 340px;
}

.search-icon {
  position: absolute;
  left: 0.75rem;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-muted);
  pointer-events: none;
}

.search-input {
  width: 100%;
  padding-left: 2.2rem;
}

.actions {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.table-card {
  overflow: hidden;
}

.empty-actions {
  display: flex;
  gap: 0.65rem;
  flex-wrap: wrap;
  justify-content: center;
}

.spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.cell-strong {
  font-weight: 600;
}

.muted-cell {
  color: var(--text-muted);
  white-space: nowrap;
}

.capitalize {
  text-transform: capitalize;
}

.actions-col {
  text-align: right;
  white-space: nowrap;
}

.row-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.icon-action {
  width: 32px;
  height: 32px;
  border-radius: 6px;
  border: 1px solid var(--border-color);
  background-color: var(--bg-card);
  color: var(--text-secondary);
  display: grid;
  place-items: center;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.icon-action:hover:not(:disabled) {
  background-color: var(--bg-subtle);
  color: var(--primary);
  border-color: #cbd5e1;
}

.icon-action.danger:hover:not(:disabled) {
  background-color: var(--danger-soft);
  color: var(--danger);
  border-color: #fecaca;
}

.icon-action:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.pagination-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.75rem;
  padding: 0.9rem 1.25rem;
  border-top: 1px solid var(--border-color);
}

.pagination-info {
  font-size: 0.82rem;
  color: var(--text-muted);
}

.pagination-controls {
  display: flex;
  gap: 0.5rem;
}

.backup-modal {
  width: 100%;
  max-width: 460px;
  padding: 1.4rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.backup-modal-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.75rem;
}

.backup-modal-head h2 {
  font-size: 1.05rem;
  font-weight: 700;
}

.backup-modal-form {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.backup-field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  font-size: 0.82rem;
  font-weight: 600;
}

.backup-modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.65rem;
}

@media (max-width: 640px) {
  .search-field {
    min-width: 100%;
    max-width: none;
  }

  .actions {
    width: 100%;
    justify-content: flex-end;
  }
}
</style>

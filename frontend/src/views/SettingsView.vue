<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FolderOpen,
  HardDrive,
  KeyRound,
  Layers,
  RefreshCw,
  Save,
  Server,
  ShieldCheck,
  Sliders,
  Upload,
} from "lucide-vue-next";

import { rotateRecoveryKey } from "../api/auth";
import {
  downloadAccountBackup,
  inspectBackupHeader,
  restoreValidatedBackup,
  validateBackupText,
} from "../api/backup";
import { API_BASE_URL } from "../api/client";
import { fetchHealthStatus } from "../api/health";
import {
  fetchPlatforms,
  fetchSettings,
  saveSettings,
  togglePlatformStatus,
} from "../api/settings";
import DemoNoticeBanner from "../components/common/DemoNoticeBanner.vue";
import StatusBadge from "../components/common/StatusBadge.vue";
import { storageStore } from "../local/storageStore";
import { authStore } from "../stores/auth";
import { applyDisplayPreferences } from "../utils/formatters";

const healthLoading = ref(false);
const apiReachable = ref(false);
const healthData = ref(null);
const healthError = ref("");
const lastChecked = ref("");

const settingsLoading = ref(false);
const settingsSaving = ref(false);
const settingsError = ref("");
const settingsNotice = ref(null);
const persistenceNote = ref("");

const platformsLoading = ref(false);
const platformsError = ref("");
const togglingPlatformId = ref(null);
const platforms = ref([]);

const backupWorking = ref(false);
const backupNotice = ref(null);
const backupExportPassword = ref("");
const pendingImportRawText = ref("");
const pendingImportHeader = ref(null);
const backupImportPassword = ref("");
const parsedBackupPreview = ref(null);
const restoreSettingsOption = ref(false);
const restoreConfirmed = ref(false);

const recoveryPassword = ref("");
const rotatingRecovery = ref(false);
const generatedRecoveryKey = ref("");
const recoveryError = ref("");

const form = reactive({
  preferences: {
    currency: "INR",
    date_format: "YYYY-MM-DD",
    default_date_range: "all",
    notifications_enabled: true,
    email_digest_enabled: false,
  },
  thresholds: {
    budget_warning_pct: "85.00",
    budget_critical_pct: "100.00",
    low_ctr_threshold: "1.00",
    high_cpa_threshold: "55.00",
    high_spend_threshold: "200.00",
  },
});

const apiStatusValue = computed(() => {
  if (healthLoading.value) return "checking";
  if (apiReachable.value && healthData.value?.api_status === "running") {
    return "connected";
  }
  return "unreachable";
});

const dbStatusValue = computed(() => {
  if (healthLoading.value) return "checking";
  if (!apiReachable.value) return "unknown";
  if (healthData.value?.database_status === "connected") {
    return "connected";
  }
  return "warning";
});

async function checkConnection() {
  healthLoading.value = true;
  healthError.value = "";
  try {
    healthData.value = await fetchHealthStatus();
    apiReachable.value = true;
  } catch (err) {
    apiReachable.value = false;
    healthData.value = null;
    healthError.value =
      err instanceof Error ? err.message : "Failed to inspect local storage engine.";
  } finally {
    healthLoading.value = false;
    lastChecked.value = new Date().toLocaleTimeString();
  }
}

async function loadSettings() {
  settingsLoading.value = true;
  settingsError.value = "";
  try {
    const res = await fetchSettings();
    Object.assign(form.preferences, res.preferences || {});
    Object.assign(form.thresholds, res.thresholds || {});
    persistenceNote.value = res.persistence_note || "";
    applyDisplayPreferences(form.preferences);
  } catch (err) {
    settingsError.value =
      err instanceof Error ? err.message : "Unable to load application settings.";
  } finally {
    settingsLoading.value = false;
  }
}

function validateSettingsForm() {
  const warningPct = Number(form.thresholds.budget_warning_pct);
  const criticalPct = Number(form.thresholds.budget_critical_pct);
  const lowCtr = Number(form.thresholds.low_ctr_threshold);
  const highCpa = Number(form.thresholds.high_cpa_threshold);
  const highSpend = Number(form.thresholds.high_spend_threshold);

  if (!Number.isFinite(warningPct) || warningPct <= 0) {
    return "Budget warning percentage must be greater than 0.";
  }
  if (!Number.isFinite(criticalPct) || criticalPct <= 0) {
    return "Budget critical percentage must be greater than 0.";
  }
  if (warningPct >= criticalPct) {
    return "Budget warning threshold must be lower than budget critical threshold.";
  }
  if (!Number.isFinite(lowCtr) || lowCtr < 0 || lowCtr > 100) {
    return "Low CTR threshold must be between 0 and 100.";
  }
  if (!Number.isFinite(highCpa) || highCpa <= 0) {
    return "High CPA threshold must be greater than 0.";
  }
  if (!Number.isFinite(highSpend) || highSpend <= 0) {
    return "High-spend threshold must be greater than 0.";
  }
  return "";
}

async function handleSaveSettings() {
  if (settingsSaving.value) return;
  settingsNotice.value = null;

  const validationError = validateSettingsForm();
  if (validationError) {
    settingsNotice.value = { type: "error", message: validationError };
    return;
  }

  settingsSaving.value = true;
  try {
    const updated = await saveSettings({
      preferences: { ...form.preferences },
      thresholds: {
        budget_warning_pct: Number(form.thresholds.budget_warning_pct).toFixed(2),
        budget_critical_pct: Number(form.thresholds.budget_critical_pct).toFixed(2),
        low_ctr_threshold: Number(form.thresholds.low_ctr_threshold).toFixed(2),
        high_cpa_threshold: Number(form.thresholds.high_cpa_threshold).toFixed(2),
        high_spend_threshold: Number(form.thresholds.high_spend_threshold).toFixed(2),
      },
    });
    Object.assign(form.preferences, updated.preferences);
    Object.assign(form.thresholds, updated.thresholds);
    persistenceNote.value = updated.persistence_note || persistenceNote.value;
    applyDisplayPreferences(updated.preferences);
    settingsNotice.value = {
      type: "success",
      message: "Preferences and alert thresholds saved persistently.",
    };
  } catch (err) {
    settingsNotice.value = {
      type: "error",
      message: err instanceof Error ? err.message : "Failed to save settings.",
    };
  } finally {
    settingsSaving.value = false;
  }
}

async function loadPlatforms() {
  platformsLoading.value = true;
  platformsError.value = "";
  try {
    const res = await fetchPlatforms();
    platforms.value = res.platforms || [];
  } catch (err) {
    platforms.value = [];
    platformsError.value =
      err instanceof Error ? err.message : "Unable to load advertising platforms.";
  } finally {
    platformsLoading.value = false;
  }
}

async function handleTogglePlatform(platform) {
  if (togglingPlatformId.value !== null) return;
  togglingPlatformId.value = platform.id;
  platformsError.value = "";

  try {
    const updated = await togglePlatformStatus(platform.id, !platform.is_active);
    const idx = platforms.value.findIndex((p) => p.id === platform.id);
    if (idx !== -1) {
      platforms.value[idx] = updated;
    }
  } catch (err) {
    platformsError.value =
      err instanceof Error ? err.message : "Failed to update platform status.";
  } finally {
    togglingPlatformId.value = null;
  }
}

onMounted(() => {
  checkConnection();
  loadSettings();
  loadPlatforms();
});

async function handleReconnectFolderAction() {
  backupNotice.value = null;
  try {
    await storageStore.selectLaptopFolder();
    await checkConnection();
    backupNotice.value = {
      type: "success",
      message: `Connected local folder: ${storageStore.state.folderName}.`,
    };
  } catch (err) {
    backupNotice.value = {
      type: "error",
      message: err?.message || "Folder connection cancelled or denied.",
    };
  }
}

async function handleExportAccountBackup() {
  if (backupWorking.value) return;
  if (!backupExportPassword.value || backupExportPassword.value.length < 8) {
    backupNotice.value = {
      type: "error",
      message: "Enter a backup encryption password of at least 8 characters before exporting.",
    };
    return;
  }
  backupWorking.value = true;
  backupNotice.value = null;
  try {
    const res = await downloadAccountBackup(backupExportPassword.value);
    backupExportPassword.value = "";
    backupNotice.value = {
      type: "success",
      message: `Exported AES-256-GCM encrypted backup '${res.filename}' (${res.summary.campaign_count} campaigns saved locally & downloaded).`,
    };
  } catch (err) {
    backupNotice.value = {
      type: "error",
      message: err?.message || "Failed to export encrypted backup.",
    };
  } finally {
    backupWorking.value = false;
  }
}

async function handleBackupFileChange(event) {
  const file = event?.target?.files?.[0];
  parsedBackupPreview.value = null;
  pendingImportRawText.value = "";
  pendingImportHeader.value = null;
  backupImportPassword.value = "";
  restoreConfirmed.value = false;
  backupNotice.value = null;
  if (!file) return;

  try {
    const rawText = await file.text();
    const header = inspectBackupHeader(rawText);
    pendingImportRawText.value = rawText;
    pendingImportHeader.value = header;

    if (!header.encrypted) {
      parsedBackupPreview.value = await validateBackupText(rawText);
    }
  } catch (err) {
    backupNotice.value = {
      type: "error",
      message: err?.message || "Selected backup file failed validation.",
    };
  }
}

async function handleDecryptBackup() {
  if (backupWorking.value || !pendingImportRawText.value) return;
  backupWorking.value = true;
  backupNotice.value = null;
  try {
    parsedBackupPreview.value = await validateBackupText(
      pendingImportRawText.value,
      backupImportPassword.value
    );
    backupImportPassword.value = "";
  } catch (err) {
    parsedBackupPreview.value = null;
    backupNotice.value = {
      type: "error",
      message: err?.message || "Incorrect backup password or corrupted backup file.",
    };
  } finally {
    backupWorking.value = false;
  }
}

function clearImportState() {
  parsedBackupPreview.value = null;
  pendingImportRawText.value = "";
  pendingImportHeader.value = null;
  backupImportPassword.value = "";
  restoreConfirmed.value = false;
}

async function handleConfirmRestore() {
  if (backupWorking.value || !parsedBackupPreview.value || !restoreConfirmed.value) return;
  backupWorking.value = true;
  backupNotice.value = null;
  try {
    const res = await restoreValidatedBackup(parsedBackupPreview.value, {
      restoreSettings: restoreSettingsOption.value,
      skipDuplicates: true,
    });
    clearImportState();
    await Promise.all([loadSettings(), loadPlatforms()]);
    backupNotice.value = {
      type: "success",
      message: `Restored ${res.imported_campaigns} campaign(s) cleanly (${res.skipped_duplicates} duplicate(s) skipped safely).`,
    };
  } catch (err) {
    backupNotice.value = {
      type: "error",
      message: err?.message || "Failed to restore backup.",
    };
  } finally {
    backupWorking.value = false;
  }
}

async function handleRotateRecoveryKey() {
  if (rotatingRecovery.value || !recoveryPassword.value) return;
  rotatingRecovery.value = true;
  recoveryError.value = "";
  generatedRecoveryKey.value = "";
  try {
    const res = await rotateRecoveryKey(recoveryPassword.value);
    generatedRecoveryKey.value = res.recovery_key;
    recoveryPassword.value = "";
  } catch (err) {
    recoveryError.value = err?.message || "Unable to regenerate recovery key.";
  } finally {
    rotatingRecovery.value = false;
  }
}
</script>

<template>
  <div class="page-stack">
    <section class="card settings-card">
      <div class="card-header">
        <div class="title-row">
          <Sliders :size="20" class="header-icon" />
          <div>
            <h2>Application Preferences &amp; Alert Thresholds</h2>
            <p class="sub">
              Configure display formatting and thresholds used by the Smart Alert Engine
            </p>
          </div>
        </div>
      </div>

      <div
        v-if="settingsNotice"
        class="notice-banner"
        :class="settingsNotice.type"
        role="status"
      >
        <CheckCircle2 v-if="settingsNotice.type === 'success'" :size="17" />
        <AlertCircle v-else :size="17" />
        <span>{{ settingsNotice.message }}</span>
      </div>

      <div v-if="settingsError" class="notice-banner error">
        <AlertCircle :size="17" />
        <span>{{ settingsError }}</span>
      </div>

      <DemoNoticeBanner
        v-if="persistenceNote"
        title="Persistence & Currency Note"
        :message="persistenceNote"
      />
      <DemoNoticeBanner
        v-else
        title="Currency Display Note"
        message="Changing the display currency updates symbol formatting only and does not convert stored campaign budget or spend figures."
      />

      <form class="settings-form" novalidate @submit.prevent="handleSaveSettings">
        <div class="section-block">
          <h3>Display &amp; Notification Preferences</h3>
          <div class="form-grid">
            <label class="field">
              <span>Currency Display (Display-Only)</span>
              <select
                v-model="form.preferences.currency"
                class="select"
                aria-label="Currency preference"
                :disabled="settingsLoading || settingsSaving"
              >
                <option value="INR">INR (₹)</option>
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
                <option value="GBP">GBP (£)</option>
              </select>
            </label>

            <label class="field">
              <span>Date Display Format</span>
              <select
                v-model="form.preferences.date_format"
                class="select"
                aria-label="Date format preference"
                :disabled="settingsLoading || settingsSaving"
              >
                <option value="YYYY-MM-DD">YYYY-MM-DD</option>
                <option value="DD/MM/YYYY">DD/MM/YYYY</option>
                <option value="MM/DD/YYYY">MM/DD/YYYY</option>
              </select>
            </label>

            <label class="field">
              <span>Dashboard Default Date Range</span>
              <select
                v-model="form.preferences.default_date_range"
                class="select"
                aria-label="Default date range preference"
                :disabled="settingsLoading || settingsSaving"
              >
                <option value="all">All Recorded Dates</option>
                <option value="last_7_days">Last 7 Days</option>
                <option value="last_30_days">Last 30 Days</option>
              </select>
            </label>
          </div>

          <div class="toggle-row">
            <label class="checkbox-field">
              <input
                v-model="form.preferences.notifications_enabled"
                type="checkbox"
                :disabled="settingsLoading || settingsSaving"
              />
              <span>Enable in-app alert notifications</span>
            </label>

            <label class="checkbox-field">
              <input
                v-model="form.preferences.email_digest_enabled"
                type="checkbox"
                :disabled="settingsLoading || settingsSaving"
              />
              <span>Prepare daily summary preference (local flag only)</span>
            </label>
          </div>
        </div>

        <div class="section-block">
          <h3>Alert Thresholds</h3>
          <div class="form-grid">
            <label class="field">
              <span>Budget Warning (%)</span>
              <input
                v-model="form.thresholds.budget_warning_pct"
                type="number"
                step="0.01"
                min="1"
                max="150"
                class="input"
                aria-label="Budget warning percentage"
                :disabled="settingsLoading || settingsSaving"
              />
            </label>

            <label class="field">
              <span>Budget Critical (%)</span>
              <input
                v-model="form.thresholds.budget_critical_pct"
                type="number"
                step="0.01"
                min="1"
                max="200"
                class="input"
                aria-label="Budget critical percentage"
                :disabled="settingsLoading || settingsSaving"
              />
            </label>

            <label class="field">
              <span>Low CTR Threshold (%)</span>
              <input
                v-model="form.thresholds.low_ctr_threshold"
                type="number"
                step="0.01"
                min="0"
                max="100"
                class="input"
                aria-label="Low CTR threshold"
                :disabled="settingsLoading || settingsSaving"
              />
            </label>

            <label class="field">
              <span>High CPA Threshold</span>
              <input
                v-model="form.thresholds.high_cpa_threshold"
                type="number"
                step="0.01"
                min="0.01"
                class="input"
                aria-label="High CPA threshold"
                :disabled="settingsLoading || settingsSaving"
              />
            </label>

            <label class="field">
              <span>High-Spend Threshold</span>
              <input
                v-model="form.thresholds.high_spend_threshold"
                type="number"
                step="0.01"
                min="0.01"
                class="input"
                aria-label="High spend threshold"
                :disabled="settingsLoading || settingsSaving"
              />
            </label>
          </div>
        </div>

        <div class="form-actions">
          <button
            type="submit"
            class="btn btn-primary"
            :disabled="settingsLoading || settingsSaving"
          >
            <Save :size="15" />
            <span>{{ settingsSaving ? "Saving..." : "Save Settings" }}</span>
          </button>
        </div>
      </form>
    </section>

    <section class="card settings-card">
      <div class="card-header">
        <div class="title-row">
          <Layers :size="20" class="header-icon" />
          <div>
            <h2>Advertising Platforms</h2>
            <p class="sub">
              Local database platform catalog (no external ad account OAuth connections)
            </p>
          </div>
        </div>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="platformsLoading"
          @click="loadPlatforms"
        >
          <RefreshCw :size="15" />
          <span>Refresh</span>
        </button>
      </div>

      <div v-if="platformsError" class="notice-banner error">
        <AlertCircle :size="17" />
        <span>{{ platformsError }}</span>
      </div>

      <div v-else-if="platformsLoading" class="muted">Loading platforms...</div>

      <div v-else-if="platforms.length === 0" class="muted">
        No advertising platforms found in the database.
      </div>

      <div v-else class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>Platform</th>
              <th>Code</th>
              <th>Campaigns</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="plat in platforms" :key="plat.id">
              <td>#{{ plat.id }}</td>
              <td class="cell-strong">{{ plat.name }}</td>
              <td><code>{{ plat.code }}</code></td>
              <td>{{ plat.campaign_count }}</td>
              <td>
                <StatusBadge :value="plat.is_active ? 'active' : 'paused'" />
              </td>
              <td>
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  :disabled="togglingPlatformId !== null"
                  @click="handleTogglePlatform(plat)"
                >
                  {{ plat.is_active ? "Disable" : "Enable" }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="card settings-card">
      <div class="card-header">
        <div class="title-row">
          <HardDrive :size="20" class="header-icon" />
          <div>
            <h2>Local Device Storage, Recovery &amp; Backups</h2>
            <p class="sub">
              Account data is encrypted in your browser&apos;s IndexedDB (or an optional laptop folder) — belongs to this browser installation with zero external uploads
            </p>
          </div>
        </div>
        <button
          v-if="storageStore.fsSupported.value"
          type="button"
          class="btn btn-secondary"
          :disabled="backupWorking"
          @click="handleReconnectFolderAction"
        >
          <FolderOpen :size="15" />
          <span>{{ storageStore.state.isLaptopFolder ? "Change / Reconnect Folder" : "Optional Laptop Folder" }}</span>
        </button>
      </div>

      <div v-if="backupNotice" class="notice-banner" :class="backupNotice.type" role="status">
        <CheckCircle2 v-if="backupNotice.type === 'success'" :size="17" />
        <AlertCircle v-else :size="17" />
        <span>{{ backupNotice.message }}</span>
      </div>

      <div class="details">
        <p><strong>Storage Mode:</strong> {{ storageStore.storageModeLabel.value }}</p>
        <p>
          <strong>Connected Location:</strong>
          <code>{{ storageStore.state.folderName || "Not selected" }}</code>
          (Account ID: <code>{{ authStore.currentUser.value?.account_id || storageStore.state.activeAccountId || "local" }}</code>)
        </p>
        <p><strong>Encryption:</strong> Web Crypto AES-256-GCM + PBKDF2-SHA256 (210,000 iterations)</p>
        <p><strong>Scope Disclosure:</strong> Local accounts and campaign data belong strictly to this browser installation (or chosen laptop folder) and do not sync automatically across devices. Export an encrypted backup to move data.</p>
      </div>

      <div class="section-block">
        <h3>Encrypted Backup &amp; Restore</h3>
        <p class="sub">
          Backups are encrypted with AES-256-GCM using a dedicated backup password (PBKDF2-SHA256, 210,000 iterations). Never lose this backup password — it is never saved on disk.
        </p>

        <div class="backup-export-row">
          <input
            v-model="backupExportPassword"
            type="password"
            class="input recovery-pw-input"
            placeholder="Set backup password (min 8 chars)"
            aria-label="Backup encryption password"
            autocomplete="new-password"
          />
          <button
            type="button"
            class="btn btn-primary"
            :disabled="backupWorking"
            @click="handleExportAccountBackup"
          >
            <Download :size="15" />
            <span>Export Encrypted Account Backup</span>
          </button>

          <label class="btn btn-secondary file-upload-btn">
            <Upload :size="15" />
            <span>Import Backup File (.json)</span>
            <input
              type="file"
              accept=".json,.adpilot.json,application/json"
              class="sr-only"
              @change="handleBackupFileChange"
            />
          </label>
        </div>

        <div
          v-if="pendingImportHeader?.encrypted && !parsedBackupPreview"
          class="restore-preview"
        >
          <strong>Encrypted AdPilot Backup Detected</strong>
          <p class="sub">
            Format: <code>{{ pendingImportHeader.format }}</code> ·
            Source: <code>{{ pendingImportHeader.source_account_id }}</code> ·
            Campaigns: <strong>{{ pendingImportHeader.campaign_count }}</strong>
          </p>
          <form class="recovery-rotate-form" @submit.prevent="handleDecryptBackup">
            <input
              v-model="backupImportPassword"
              type="password"
              class="input recovery-pw-input"
              placeholder="Enter backup decryption password"
              aria-label="Backup decryption password"
              autocomplete="current-password"
              required
            />
            <button type="submit" class="btn btn-primary" :disabled="backupWorking || !backupImportPassword">
              <ShieldCheck :size="15" />
              <span>{{ backupWorking ? "Decrypting..." : "Decrypt & Validate Backup" }}</span>
            </button>
            <button type="button" class="btn btn-secondary" @click="clearImportState">
              Cancel
            </button>
          </form>
        </div>

        <div v-if="parsedBackupPreview" class="restore-preview">
          <strong>Validated Backup Ready to Restore</strong>
          <p v-if="parsedBackupPreview.legacy_plaintext" class="legacy-warn">
            Notice: This is a legacy Stage 9C unencrypted backup file. Export fresh backups after restoring to store them AES-256-GCM encrypted.
          </p>
          <p class="sub">
            Format: <code>{{ parsedBackupPreview.format }}</code> ·
            Source: <code>{{ parsedBackupPreview.source_account_id }}</code> ·
            Campaigns: <strong>{{ parsedBackupPreview.campaign_count }}</strong> ·
            Metrics: <strong>{{ parsedBackupPreview.metric_count }}</strong>
          </p>
          <div class="toggle-row">
            <label v-if="parsedBackupPreview.has_settings" class="checkbox-field">
              <input v-model="restoreSettingsOption" type="checkbox" />
              <span>Also restore preferences and alert thresholds</span>
            </label>
            <label class="checkbox-field">
              <input v-model="restoreConfirmed" type="checkbox" />
              <span>Confirm restoring validated backup into this local account (existing campaigns are preserved safely)</span>
            </label>
          </div>
          <div class="backup-actions">
            <button
              type="button"
              class="btn btn-primary"
              :disabled="!restoreConfirmed || backupWorking"
              @click="handleConfirmRestore"
            >
              <ShieldCheck :size="15" />
              <span>{{ backupWorking ? "Restoring..." : "Confirm & Restore Backup" }}</span>
            </button>
            <button
              type="button"
              class="btn btn-secondary"
              @click="clearImportState"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>

      <div class="section-block">
        <h3>Local Recovery Key</h3>
        <p class="sub">
          Generate a fresh Local Recovery Key if you misplaced your previous one. Requires your current password.
        </p>
        <div v-if="recoveryError" class="notice-banner error">{{ recoveryError }}</div>
        <div v-if="generatedRecoveryKey" class="notice-banner success">
          <KeyRound :size="16" />
          <span>New Recovery Key (save safely): <code>{{ generatedRecoveryKey }}</code></span>
        </div>
        <form class="recovery-rotate-form" @submit.prevent="handleRotateRecoveryKey">
          <input
            v-model="recoveryPassword"
            type="password"
            class="input recovery-pw-input"
            placeholder="Enter current password to rotate key"
            autocomplete="current-password"
          />
          <button
            type="submit"
            class="btn btn-secondary"
            :disabled="rotatingRecovery || !recoveryPassword"
          >
            <KeyRound :size="15" />
            <span>{{ rotatingRecovery ? "Generating..." : "Generate New Recovery Key" }}</span>
          </button>
        </form>
      </div>
    </section>

    <section class="card settings-card">
      <div class="card-header">
        <div class="title-row">
          <Server :size="20" class="header-icon" />
          <div>
            <h2>System &amp; Local Storage Status</h2>
            <p class="sub">
              Inspecting Local-First Engine at <code>{{ API_BASE_URL }}</code> (zero external user-data transmission)
            </p>
          </div>
        </div>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="healthLoading"
          @click="checkConnection"
        >
          <RefreshCw :size="15" />
          <span>{{ healthLoading ? "Checking..." : "Refresh Status" }}</span>
        </button>
      </div>

      <div class="status-grid">
        <div class="status-box">
          <span>Local-First Engine</span>
          <StatusBadge :value="apiStatusValue" />
        </div>

        <div class="status-box">
          <span>Encrypted Device Storage</span>
          <StatusBadge
            :value="dbStatusValue === 'warning' ? 'unavailable' : dbStatusValue"
          />
        </div>
      </div>

      <div class="details">
        <p><strong>Storage Mode:</strong> <code>{{ API_BASE_URL }}</code></p>
        <p v-if="healthData">
          <strong>Application Version:</strong> {{ healthData.version }} ({{ healthData.environment }})
        </p>
        <p v-if="healthData?.database_detail">
          <strong>Storage Detail:</strong> {{ healthData.database_detail }}
        </p>
        <p v-if="healthError" class="err">{{ healthError }}</p>
        <p v-if="lastChecked" class="muted">Last checked: {{ lastChecked }}</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.settings-card {
  padding: 1.4rem;
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 1rem;
}

.title-row {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
}

.header-icon {
  color: var(--primary);
  margin-top: 2px;
}

.settings-card h2 {
  font-size: 1.02rem;
  font-weight: 700;
  color: var(--text-primary);
  letter-spacing: -0.01em;
}

.sub {
  font-size: 0.82rem;
  color: var(--text-muted);
}

.settings-form {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.section-block {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--border-color);
}

.section-block h3 {
  font-size: 0.92rem;
  font-weight: 700;
  color: var(--text-primary);
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.38rem;
  font-size: 0.82rem;
  font-weight: 600;
  color: #374151;
  min-width: 0;
}

.field :deep(.input),
.field :deep(.select),
.field > .input,
.field > .select {
  width: 100%;
  min-width: 0;
}

.toggle-row {
  display: flex;
  flex-wrap: wrap;
  gap: 1.25rem;
  padding-top: 0.25rem;
}

.checkbox-field {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  font-size: 0.86rem;
  font-weight: 500;
  color: #111827;
  cursor: pointer;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  padding-top: 0.25rem;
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

.status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 0.9rem;
}

.status-box {
  background-color: #f3f4f6;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 0.9rem 1rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.88rem;
  font-weight: 600;
}

.details {
  border-top: 1px solid #e5e7eb;
  padding-top: 0.9rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  font-size: 0.875rem;
  color: #111827;
  overflow-wrap: anywhere;
}

.cell-strong {
  font-weight: 600;
}

.btn-sm {
  padding: 0.35rem 0.7rem;
  font-size: 0.8rem;
}

.err {
  color: var(--danger);
}

.muted {
  color: var(--text-muted);
  font-size: 0.82rem;
}

.backup-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
}

.backup-export-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
  align-items: center;
}

.legacy-warn {
  margin: 0;
  padding: 0.5rem 0.7rem;
  border-radius: 6px;
  background-color: #ffffff;
  border-left: 3px solid #d97706;
  font-size: 0.8rem;
  color: #92400e;
}

.file-upload-btn {
  cursor: pointer;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  border: 0;
}

.restore-preview {
  background-color: #f3f4f6;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 0.9rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.recovery-rotate-form {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
  align-items: center;
}

.recovery-pw-input {
  min-width: 240px;
  max-width: 320px;
  flex: 1;
}
</style>

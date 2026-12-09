<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import {
  AlertTriangle,
  Copy,
  Download,
  FolderOpen,
  HardDrive,
  KeyRound,
  Lock,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-vue-next";
import { logoutUser, unlockWorkspace } from "../../api/auth";
import { storageStore } from "../../local/storageStore";
import { authStore } from "../../stores/auth";

const router = useRouter();
const emit = defineEmits(["unlocked"]);

const unlockPassword = ref("");
const working = ref(false);
const errorMsg = ref("");
const copied = ref(false);

async function handleReconnect() {
  if (working.value) return;
  working.value = true;
  errorMsg.value = "";
  try {
    await storageStore.reconnectFolder();
    emit("unlocked");
  } catch (err) {
    errorMsg.value = err?.message || "Unable to reconnect local folder.";
  } finally {
    working.value = false;
  }
}

async function handleSelectNewFolder() {
  if (working.value) return;
  working.value = true;
  errorMsg.value = "";
  try {
    await storageStore.selectLaptopFolder();
    emit("unlocked");
  } catch (err) {
    errorMsg.value = err?.message || "Folder selection failed.";
  } finally {
    working.value = false;
  }
}

async function handleUseFallback() {
  if (working.value) return;
  working.value = true;
  errorMsg.value = "";
  try {
    await storageStore.useFallbackStorage();
    emit("unlocked");
  } catch (err) {
    errorMsg.value = err?.message || "Fallback browser storage unavailable.";
  } finally {
    working.value = false;
  }
}

async function handleUnlock() {
  if (working.value || !unlockPassword.value) return;
  working.value = true;
  errorMsg.value = "";
  try {
    await unlockWorkspace(unlockPassword.value);
    unlockPassword.value = "";
    emit("unlocked");
  } catch (err) {
    errorMsg.value = err?.message || "Incorrect password for this local account.";
  } finally {
    working.value = false;
  }
}

async function handleSignOut() {
  await logoutUser();
  authStore.clearSession("");
  if (router) {
    await router.push("/login");
  }
}

function copyRecoveryKey() {
  const key = storageStore.state.pendingRecoveryKey;
  if (!key) return;
  if (navigator?.clipboard?.writeText) {
    navigator.clipboard.writeText(key).catch(() => {});
  }
  copied.value = true;
  setTimeout(() => {
    copied.value = false;
  }, 2500);
}

function downloadRecoveryKey() {
  const key = storageStore.state.pendingRecoveryKey;
  if (!key) return;
  const email = authStore.currentUser.value?.email || "account";
  const content = [
    "AdPilot Local Account Recovery Key",
    "==================================",
    `Account: ${email}`,
    `Folder ID: ${storageStore.state.pendingRecoveryAccountId || authStore.currentUser.value?.account_id || "unknown"}`,
    `Recovery Key: ${key}`,
    "",
    "IMPORTANT: AdPilot stores your account and campaigns locally on your device.",
    "Keep this key in a safe place. If you forget your password and lose both this",
    "recovery key and your backups, your encrypted data cannot be recovered.",
  ].join("\n");
  const blob = new Blob([content], { type: "text/plain;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", "adpilot-recovery-key.txt");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
</script>

<template>
  <div class="local-guard-stack">
    <!-- Fallback Transparency Notice -->
    <div v-if="storageStore.isFallbackMode.value" class="guard-banner info" role="status">
      <div class="guard-row">
        <HardDrive :size="16" class="guard-icon" />
        <div>
          <strong>Browser Private Storage Active ({{ storageStore.storageModeLabel.value }}):</strong>
          <span>
            This mode stores encrypted data inside browser storage rather than a user-selected laptop folder. Clearing browser site data can remove it — export backups regularly in Settings.
          </span>
        </div>
      </div>
    </div>

    <!-- Non-destructive Corruption Warnings -->
    <div
      v-if="storageStore.state.corruptionWarnings.length > 0"
      class="guard-banner warn"
      role="alert"
    >
      <div class="guard-row">
        <AlertTriangle :size="16" class="guard-icon" />
        <div>
          <strong>Local File Notice:</strong>
          <ul class="warn-list">
            <li v-for="w in storageStore.state.corruptionWarnings" :key="w">{{ w }}</li>
          </ul>
        </div>
      </div>
      <button
        type="button"
        class="dismiss-btn"
        aria-label="Dismiss file warning"
        @click="storageStore.clearCorruptionWarnings()"
      >
        <X :size="15" />
      </button>
    </div>

    <!-- One-time Local Recovery Key Reminder -->
    <div v-if="storageStore.state.pendingRecoveryKey" class="guard-banner recovery" role="status">
      <div class="guard-row">
        <KeyRound :size="17" class="guard-icon" />
        <div class="recovery-body">
          <strong>Save Your Local Recovery Key</strong>
          <p>
            AdPilot never stores your data on external servers. Save this key to recover your local password if forgotten:
          </p>
          <code class="recovery-code">{{ storageStore.state.pendingRecoveryKey }}</code>
          <div class="recovery-actions">
            <button type="button" class="btn btn-secondary btn-xs" @click="copyRecoveryKey">
              <Copy :size="13" />
              <span>{{ copied ? "Copied" : "Copy Key" }}</span>
            </button>
            <button type="button" class="btn btn-secondary btn-xs" @click="downloadRecoveryKey">
              <Download :size="13" />
              <span>Download .txt</span>
            </button>
          </div>
        </div>
      </div>
      <button
        type="button"
        class="dismiss-btn"
        aria-label="Dismiss recovery key banner"
        @click="storageStore.clearPendingRecoveryKey()"
      >
        <X :size="15" />
      </button>
    </div>

    <!-- Blocking Guard 1: Folder Permission Needs Reconnect or Folder Not Selected -->
    <section
      v-if="authStore.isAuthenticated.value && !storageStore.isConnected.value"
      class="card guard-card"
      role="region"
      aria-label="Reconnect local storage folder"
    >
      <div class="guard-card-head">
        <span class="guard-badge">
          <FolderOpen :size="20" />
        </span>
        <div>
          <h2>Reconnect Your Local AdPilot Folder</h2>
          <p>
            {{
              storageStore.needsReconnect.value
                ? `Your browser requires permission to read and write '${storageStore.state.folderName}' again after refreshing or reopening.`
                : "Select your AdPilot laptop folder (or browser fallback storage) to load your local campaigns and analytics."
            }}
          </p>
        </div>
      </div>

      <div v-if="errorMsg" class="guard-error">{{ errorMsg }}</div>

      <div class="guard-actions">
        <button
          v-if="storageStore.needsReconnect.value"
          type="button"
          class="btn btn-primary"
          :disabled="working"
          @click="handleReconnect"
        >
          <RefreshCw :size="15" />
          <span>{{ working ? "Connecting..." : "Reconnect Folder Access" }}</span>
        </button>

        <button
          v-if="storageStore.fsSupported.value"
          type="button"
          class="btn"
          :class="storageStore.needsReconnect.value ? 'btn-secondary' : 'btn-primary'"
          :disabled="working"
          @click="handleSelectNewFolder"
        >
          <FolderOpen :size="15" />
          <span>Select Laptop Folder</span>
        </button>

        <button
          v-if="!storageStore.fsSupported.value || storageStore.needsReconnect.value"
          type="button"
          class="btn btn-secondary"
          :disabled="working"
          @click="handleUseFallback"
        >
          <HardDrive :size="15" />
          <span>Use Browser IndexedDB Storage</span>
        </button>

        <button type="button" class="btn btn-secondary" @click="handleSignOut">
          Sign Out
        </button>
      </div>
    </section>

    <!-- Blocking Guard 2: Connected Folder Locked After Closing & Reopening Browser -->
    <section
      v-else-if="authStore.isAuthenticated.value && storageStore.isConnected.value && !storageStore.state.unlocked"
      class="card guard-card"
      role="region"
      aria-label="Unlock encrypted local workspace"
    >
      <div class="guard-card-head">
        <span class="guard-badge">
          <Lock :size="20" />
        </span>
        <div>
          <h2>Unlock Encrypted Local Workspace</h2>
          <p>
            Your workspace encryption key is cleared whenever you close the browser. Enter your password for
            <strong>{{ authStore.currentUser.value?.email }}</strong> to decrypt your local folder (no server request is made).
          </p>
        </div>
      </div>

      <div v-if="errorMsg" class="guard-error">{{ errorMsg }}</div>

      <form class="unlock-form" @submit.prevent="handleUnlock">
        <input
          v-model="unlockPassword"
          type="password"
          class="input unlock-input"
          placeholder="Enter your local account password"
          autocomplete="current-password"
          :disabled="working"
          required
        />
        <button type="submit" class="btn btn-primary" :disabled="working || !unlockPassword">
          <ShieldCheck :size="15" />
          <span>{{ working ? "Unlocking..." : "Unlock Workspace" }}</span>
        </button>
        <button type="button" class="btn btn-secondary" @click="handleSignOut">
          Sign Out
        </button>
      </form>
    </section>
  </div>
</template>

<style scoped>
.local-guard-stack {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  margin-bottom: 1.1rem;
}

.guard-banner {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.85rem 1rem;
  border-radius: 10px;
  font-size: 0.84rem;
  line-height: 1.45;
  border: 1px solid #e5e7eb;
  background-color: #f3f4f6;
  color: #111827;
}

.guard-banner.info {
  border-left: 3px solid #2563eb;
}

.guard-banner.warn {
  border-left: 3px solid #d97706;
}

.guard-banner.recovery {
  border-left: 3px solid #172554;
  background-color: #ffffff;
}

.guard-row {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
}

.guard-icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: #172554;
}

.warn-list {
  margin: 0.25rem 0 0 1.1rem;
  padding: 0;
}

.recovery-body {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.recovery-code {
  display: inline-block;
  padding: 0.35rem 0.65rem;
  border-radius: 6px;
  background-color: #f3f4f6;
  border: 1px solid #d1d5db;
  font-weight: 700;
  color: #172554;
  width: fit-content;
}

.recovery-actions {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.15rem;
}

.btn-xs {
  padding: 0.28rem 0.6rem;
  font-size: 0.76rem;
}

.dismiss-btn {
  background: transparent;
  border: none;
  color: #6b7280;
  cursor: pointer;
  padding: 0.2rem;
}

.guard-card {
  padding: 1.35rem;
  border: 1px solid #cbd5e1;
  border-left: 4px solid #2563eb;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.guard-card-head {
  display: flex;
  align-items: flex-start;
  gap: 0.85rem;
}

.guard-badge {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background-color: #172554;
  color: #ffffff;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.guard-card-head h2 {
  font-size: 1.05rem;
  font-weight: 700;
  color: #111827;
}

.guard-card-head p {
  margin-top: 0.25rem;
  font-size: 0.86rem;
  color: #4b5563;
  line-height: 1.45;
}

.guard-error {
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
  background-color: #f3f4f6;
  border-left: 3px solid #dc2626;
  color: #b91c1c;
  font-size: 0.83rem;
}

.guard-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
}

.unlock-form {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
  align-items: center;
}

.unlock-input {
  min-width: 240px;
  flex: 1;
  max-width: 340px;
}
</style>

<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  Download,
  Eye,
  EyeOff,
  FolderOpen,
  HardDrive,
  ShieldCheck,
} from "lucide-vue-next";
import { registerUser } from "../api/auth";
import { fetchSettings } from "../api/settings";
import AuthSplitLayout from "../components/auth/AuthSplitLayout.vue";
import { storageStore } from "../local/storageStore";
import { authStore } from "../stores/auth";
import { applyDisplayPreferences } from "../utils/formatters";

const router = useRouter();

const fullName = ref("");
const email = ref("");
const password = ref("");
const confirmPassword = ref("");
const showPassword = ref(false);
const submitting = ref(false);
const pickingFolder = ref(false);
const errorMessage = ref("");

const createdRecoveryKey = ref("");
const createdAccountId = ref("");
const copiedKey = ref(false);

const folderConnected = computed(() => storageStore.isConnected.value);
const folderLabel = computed(() => {
  if (!folderConnected.value) return "No storage folder selected";
  return `${storageStore.storageModeLabel.value}: ${storageStore.state.folderName}`;
});

onMounted(async () => {
  await storageStore.initStorage();
});

async function handleSelectFolder() {
  if (pickingFolder.value) return;
  pickingFolder.value = true;
  errorMessage.value = "";
  try {
    await storageStore.selectLaptopFolder();
  } catch (err) {
    errorMessage.value = err?.message || "Unable to access selected folder.";
  } finally {
    pickingFolder.value = false;
  }
}

async function handleReconnectFolder() {
  if (pickingFolder.value) return;
  pickingFolder.value = true;
  errorMessage.value = "";
  try {
    await storageStore.reconnectFolder();
  } catch (err) {
    errorMessage.value = err?.message || "Unable to reconnect saved folder.";
  } finally {
    pickingFolder.value = false;
  }
}

async function handleUseFallback() {
  if (pickingFolder.value) return;
  pickingFolder.value = true;
  errorMessage.value = "";
  try {
    await storageStore.useFallbackStorage();
  } catch (err) {
    errorMessage.value = err?.message || "Browser fallback storage is unavailable.";
  } finally {
    pickingFolder.value = false;
  }
}

function validateForm() {
  if (!folderConnected.value) {
    return "Please select a storage folder on your laptop (or fallback storage) first.";
  }
  if (fullName.value.trim().length < 2) {
    return "Full name must be at least 2 characters.";
  }
  const cleanedEmail = email.value.trim();
  if (!cleanedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanedEmail)) {
    return "Please enter a valid email address.";
  }
  if (password.value.length < 8) {
    return "Password must be at least 8 characters long.";
  }
  if (!/[A-Za-z]/.test(password.value) || !/\d/.test(password.value)) {
    return "Password must include both letters and numbers.";
  }
  if (password.value !== confirmPassword.value) {
    return "Passwords do not match.";
  }
  return "";
}

async function handleSubmit() {
  errorMessage.value = "";
  const validationError = validateForm();
  if (validationError) {
    errorMessage.value = validationError;
    return;
  }

  submitting.value = true;
  try {
    const data = await registerUser({
      full_name: fullName.value.trim(),
      email: email.value.trim(),
      password: password.value,
    });
    authStore.setSession(data);

    try {
      const settings = await fetchSettings();
      if (settings?.preferences) {
        applyDisplayPreferences(settings.preferences);
      }
    } catch {
      // Non-blocking fallback
    }

    if (data.recovery_key) {
      createdRecoveryKey.value = data.recovery_key;
      createdAccountId.value = data.user?.account_id || "";
    } else {
      await router.push("/");
    }
  } catch (err) {
    errorMessage.value = err?.message || "Unable to create local account. Please try again.";
  } finally {
    submitting.value = false;
  }
}

function copyRecoveryKey() {
  if (!createdRecoveryKey.value) return;
  if (navigator?.clipboard?.writeText) {
    navigator.clipboard.writeText(createdRecoveryKey.value).catch(() => {});
  }
  copiedKey.value = true;
  setTimeout(() => {
    copiedKey.value = false;
  }, 2000);
}

function downloadRecoveryKeyFile() {
  if (!createdRecoveryKey.value) return;
  const text = [
    "AdPilot Local Account Recovery Key",
    "==================================",
    `Email: ${email.value.trim().toLowerCase()}`,
    `Account Folder: ${createdAccountId.value || "user_account"}`,
    `Recovery Key: ${createdRecoveryKey.value}`,
    "",
    "Keep this key and your AdPilot folder backed up safely.",
  ].join("\n");
  const blob = new Blob([text], { type: "text/plain;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", "adpilot-recovery-key.txt");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

async function continueToDashboard() {
  await router.push("/");
}
</script>

<template>
  <AuthSplitLayout>
    <!-- Step 2: Recovery Key Confirmation -->
    <div v-if="createdRecoveryKey" class="form-stack">
      <div class="form-head">
        <h1>Local Account Created</h1>
        <p>
          Saved encrypted in folder <code>{{ createdAccountId || "AdPilot/Accounts" }}</code>.
        </p>
      </div>

      <div class="banner banner-info" role="status">
        <ShieldCheck :size="17" class="banner-icon info-icon" />
        <div>
          <strong>Save Your Local Recovery Key</strong>
          <p class="banner-copy">
            AdPilot never sends passwords or accounts to external servers. If you forget your password, this key is the only way to unlock your encrypted local data:
          </p>
        </div>
      </div>

      <div class="recovery-box">
        <code class="recovery-value">{{ createdRecoveryKey }}</code>
        <div class="recovery-btns">
          <button type="button" class="btn btn-secondary btn-sm" @click="copyRecoveryKey">
            <Copy :size="14" />
            <span>{{ copiedKey ? "Copied" : "Copy Key" }}</span>
          </button>
          <button type="button" class="btn btn-secondary btn-sm" @click="downloadRecoveryKeyFile">
            <Download :size="14" />
            <span>Download .txt</span>
          </button>
        </div>
      </div>

      <button type="button" class="btn btn-primary auth-submit-btn" @click="continueToDashboard">
        Continue to Workspace
      </button>
    </div>

    <!-- Step 1: Registration Form + Local Folder Selection -->
    <div v-else class="form-stack">
      <div class="form-head">
        <h1>Create Account</h1>
        <p>Set up your local-first AdPilot workspace.</p>
      </div>

      <div class="banner banner-info" role="note">
        <ShieldCheck :size="17" class="banner-icon info-icon" />
        <p class="banner-copy">
          Your AdPilot account and campaign information are stored locally on your device using browser IndexedDB (or an optional folder on your laptop). Local accounts belong only to this browser installation and cannot sync across devices. AdPilot does not upload your campaign data to an external cloud database. Keep a backup of this folder or export an encrypted backup regularly.
        </p>
      </div>

      <div class="folder-box">
        <div class="folder-status-row">
          <CheckCircle2 v-if="folderConnected" :size="16" class="ok-icon" />
          <FolderOpen v-else :size="16" class="folder-icon" />
          <div class="folder-meta">
            <strong>{{ folderConnected ? "Local Storage Ready" : "Local Storage Required" }}</strong>
            <span>{{ folderLabel }}</span>
          </div>
        </div>

        <div class="folder-actions">
          <button
            v-if="storageStore.needsReconnect.value"
            type="button"
            class="btn btn-primary btn-sm"
            :disabled="pickingFolder"
            @click="handleReconnectFolder"
          >
            Reconnect Saved Folder
          </button>

          <button
            v-if="storageStore.fsSupported.value"
            type="button"
            class="btn btn-sm btn-secondary"
            :disabled="pickingFolder"
            @click="handleSelectFolder"
          >
            <FolderOpen :size="14" />
            <span>{{ storageStore.state.isLaptopFolder ? "Change Laptop Folder" : "Use Optional Laptop Folder" }}</span>
          </button>

          <button
            v-if="storageStore.state.isLaptopFolder || !folderConnected"
            type="button"
            class="btn btn-secondary btn-sm"
            :disabled="pickingFolder"
            @click="handleUseFallback"
          >
            <HardDrive :size="14" />
            <span>Use Browser IndexedDB Storage</span>
          </button>
        </div>

        <p v-if="!storageStore.state.isLaptopFolder" class="fallback-note">
          Browser IndexedDB storage stays private inside this browser installation on your laptop. Exporting a backup protects your data if you clear site data or switch browsers.
        </p>
      </div>

      <div v-if="errorMessage || storageStore.state.lastError" class="banner banner-error" role="alert">
        <AlertCircle :size="16" class="banner-icon" />
        <span>{{ errorMessage || storageStore.state.lastError }}</span>
      </div>

      <form class="auth-form" novalidate @submit.prevent="handleSubmit">
        <div class="field-group">
          <label for="register-name">Name</label>
          <input
            id="register-name"
            v-model="fullName"
            type="text"
            class="input auth-input"
            autocomplete="name"
            placeholder="Alex Rivera"
            required
          />
        </div>

        <div class="field-group">
          <label for="register-email">Email</label>
          <input
            id="register-email"
            v-model="email"
            type="email"
            class="input auth-input"
            autocomplete="email"
            placeholder="name@company.com"
            required
          />
        </div>

        <div class="field-group">
          <label for="register-password">Password</label>
          <div class="input-wrap">
            <input
              id="register-password"
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              class="input auth-input auth-input-pw"
              autocomplete="new-password"
              placeholder="At least 8 characters with letters &amp; numbers"
              required
            />
            <button
              type="button"
              class="toggle-pw-btn"
              :aria-label="showPassword ? 'Hide password' : 'Show password'"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" :size="16" />
              <Eye v-else :size="16" />
            </button>
          </div>
        </div>

        <div class="field-group">
          <label for="register-confirm-password">Confirm password</label>
          <input
            id="register-confirm-password"
            v-model="confirmPassword"
            :type="showPassword ? 'text' : 'password'"
            class="input auth-input"
            autocomplete="new-password"
            placeholder="Re-enter your password"
            required
          />
        </div>

        <button type="submit" class="btn btn-primary auth-submit-btn" :disabled="submitting">
          {{ submitting ? "Creating local account..." : "Create Account" }}
        </button>
      </form>

      <div class="auth-footer">
        <span>Already have an account?</span>
        <RouterLink to="/login" class="auth-link">Sign In</RouterLink>
      </div>
    </div>
  </AuthSplitLayout>
</template>

<style scoped>
.form-stack {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.form-head {
  text-align: center;
}

.form-head h1 {
  font-size: 1.38rem;
  font-weight: 700;
  color: #111827;
  letter-spacing: -0.02em;
}

.form-head p {
  margin-top: 0.3rem;
  font-size: 0.875rem;
  color: #6b7280;
}

.banner {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  padding: 0.72rem 0.85rem;
  border-radius: 8px;
  font-size: 0.8rem;
  line-height: 1.42;
}

.banner-icon {
  flex-shrink: 0;
  margin-top: 2px;
}

.info-icon {
  color: #2563eb;
}

.banner-info {
  background-color: #f3f4f6;
  color: #111827;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #2563eb;
}

.banner-copy {
  margin: 0;
}

.banner-error {
  background-color: #f3f4f6;
  color: #b91c1c;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #dc2626;
}

.folder-box {
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 0.78rem 0.85rem;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.folder-status-row {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
}

.folder-icon {
  color: #172554;
  flex-shrink: 0;
  margin-top: 2px;
}

.ok-icon {
  color: #16a34a;
  flex-shrink: 0;
  margin-top: 2px;
}

.folder-meta {
  display: flex;
  flex-direction: column;
  font-size: 0.8rem;
  color: #111827;
}

.folder-meta span {
  color: #4b5563;
  font-size: 0.76rem;
}

.folder-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.btn-sm {
  padding: 0.35rem 0.65rem;
  font-size: 0.78rem;
}

.fallback-note {
  margin: 0;
  font-size: 0.74rem;
  color: #4b5563;
  line-height: 1.4;
}

.recovery-box {
  background-color: #f3f4f6;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  padding: 0.9rem;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.65rem;
}

.recovery-value {
  font-size: 0.95rem;
  font-weight: 700;
  color: #172554;
  letter-spacing: 0.03em;
}

.recovery-btns {
  display: flex;
  gap: 0.5rem;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.field-group label {
  font-size: 0.8125rem;
  font-weight: 600;
  color: #111827;
}

.input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.auth-input {
  width: 100%;
  height: 40px;
}

.auth-input-pw {
  padding-right: 2.5rem;
}

.toggle-pw-btn {
  position: absolute;
  right: 0.45rem;
  background: transparent;
  border: none;
  color: #6b7280;
  cursor: pointer;
  display: grid;
  place-items: center;
  padding: 0.32rem;
  border-radius: 6px;
}

.toggle-pw-btn:hover {
  color: #111827;
  background-color: #f3f4f6;
}

.auth-submit-btn {
  height: 40px;
  width: 100%;
  margin-top: 0.25rem;
}

.auth-footer {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.35rem;
  padding-top: 0.9rem;
  border-top: 1px solid #e5e7eb;
  font-size: 0.85rem;
  color: #6b7280;
}

.auth-link {
  color: #2563eb;
  font-weight: 600;
  text-decoration: none;
}

.auth-link:hover {
  text-decoration: underline;
}
</style>

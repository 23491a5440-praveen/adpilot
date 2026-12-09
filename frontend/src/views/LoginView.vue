<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  FolderOpen,
  HardDrive,
} from "lucide-vue-next";
import { loginUser } from "../api/auth";
import { fetchSettings } from "../api/settings";
import AuthSplitLayout from "../components/auth/AuthSplitLayout.vue";
import { storageStore } from "../local/storageStore";
import { authStore } from "../stores/auth";
import { applyDisplayPreferences } from "../utils/formatters";

const route = useRoute();
const router = useRouter();

const email = ref("");
const password = ref("");
const showPassword = ref(false);
const submitting = ref(false);
const pickingFolder = ref(false);
const errorMessage = ref("");

const folderConnected = computed(() => storageStore.isConnected.value);
const folderLabel = computed(() => {
  if (folderConnected.value) {
    return `${storageStore.storageModeLabel.value}: ${storageStore.state.folderName}`;
  }
  if (storageStore.needsReconnect.value) {
    return `Permission required for '${storageStore.state.folderName}'`;
  }
  return "Select local storage or allow browser IndexedDB to sign in";
});

const sessionBanner = computed(() => {
  if (authStore.state.sessionNotice) return authStore.state.sessionNotice;
  if (route.query?.expired === "1") {
    return "Your session has expired. Please sign in again.";
  }
  return "";
});

onMounted(async () => {
  errorMessage.value = "";
  await storageStore.initStorage();
});

async function handleSelectFolder() {
  if (pickingFolder.value) return;
  pickingFolder.value = true;
  errorMessage.value = "";
  try {
    await storageStore.selectLaptopFolder();
  } catch (err) {
    errorMessage.value = err?.message || "Folder selection failed.";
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
    errorMessage.value = err?.message || "Fallback browser storage is unavailable.";
  } finally {
    pickingFolder.value = false;
  }
}

function validateForm() {
  if (!folderConnected.value) {
    return "Select or reconnect your AdPilot storage folder before signing in.";
  }
  const cleanedEmail = email.value.trim();
  if (!cleanedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanedEmail)) {
    return "Please enter a valid email address.";
  }
  if (!password.value) {
    return "Password is required.";
  }
  return "";
}

function getSafeRedirect() {
  const target = route.query?.redirect;
  if (typeof target === "string" && target.startsWith("/") && !target.startsWith("//")) {
    return target;
  }
  return "/";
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
    const data = await loginUser({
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
      // Non-blocking: views function with defaults if settings fetch fails.
    }

    await router.push(getSafeRedirect());
  } catch (err) {
    errorMessage.value = err?.message || "Unable to sign in. Please verify your local credentials.";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <AuthSplitLayout>
    <div class="form-stack">
      <div class="form-head">
        <h1>Welcome Back</h1>
        <p>Sign in to your local AdPilot workspace.</p>
      </div>

      <div class="folder-box">
        <div class="folder-status-row">
          <CheckCircle2 v-if="folderConnected" :size="16" class="ok-icon" />
          <FolderOpen v-else :size="16" class="folder-icon" />
          <div class="folder-meta">
            <strong>{{ folderConnected ? "Local Storage Connected" : "Local Account Storage" }}</strong>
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
            class="btn btn-sm"
            :class="folderConnected || storageStore.needsReconnect.value ? 'btn-secondary' : 'btn-primary'"
            :disabled="pickingFolder"
            @click="handleSelectFolder"
          >
            <FolderOpen :size="14" />
            <span>{{ storageStore.state.isLaptopFolder ? "Change Folder" : "Optional Laptop Folder" }}</span>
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

        <p class="fallback-note">
          Local accounts belong to this browser installation on your device and cannot sync across devices.
        </p>
      </div>

      <div v-if="sessionBanner" class="banner banner-warning" role="status">
        <AlertCircle :size="16" class="banner-icon" />
        <span>{{ sessionBanner }}</span>
      </div>

      <div v-if="errorMessage || storageStore.state.lastError" class="banner banner-error" role="alert">
        <AlertCircle :size="16" class="banner-icon" />
        <span>{{ errorMessage || storageStore.state.lastError }}</span>
      </div>

      <form class="auth-form" novalidate @submit.prevent="handleSubmit">
        <div class="field-group">
          <label for="login-email">Email address</label>
          <input
            id="login-email"
            v-model="email"
            type="email"
            class="input auth-input"
            autocomplete="email"
            placeholder="name@company.com"
            required
          />
        </div>

        <div class="field-group">
          <div class="label-row">
            <label for="login-password">Password</label>
            <RouterLink to="/forgot-password" class="forgot-link">Forgot Password?</RouterLink>
          </div>
          <div class="input-wrap">
            <input
              id="login-password"
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              class="input auth-input auth-input-pw"
              autocomplete="current-password"
              placeholder="Enter your password"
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

        <button type="submit" class="btn btn-primary auth-submit-btn" :disabled="submitting">
          {{ submitting ? "Signing in locally..." : "Sign In" }}
        </button>
      </form>

      <div class="auth-footer">
        <span>Don't have an account?</span>
        <RouterLink to="/register" class="auth-link">Create Account</RouterLink>
      </div>
    </div>
  </AuthSplitLayout>
</template>

<style scoped>
.form-stack {
  display: flex;
  flex-direction: column;
  gap: 1.05rem;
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

.fallback-note {
  font-size: 0.74rem;
  color: #4b5563;
  line-height: 1.38;
  margin: 0;
}

.btn-sm {
  padding: 0.35rem 0.65rem;
  font-size: 0.78rem;
}

.banner {
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  padding: 0.7rem 0.85rem;
  border-radius: 8px;
  font-size: 0.83rem;
  line-height: 1.4;
}

.banner-icon {
  flex-shrink: 0;
  margin-top: 2px;
}

.banner-warning {
  background-color: #f3f4f6;
  color: #111827;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #2563eb;
}

.banner-error {
  background-color: #f3f4f6;
  color: #b91c1c;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #dc2626;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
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

.label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.forgot-link {
  font-size: 0.79rem;
  font-weight: 600;
  color: #2563eb;
  text-decoration: none;
}

.forgot-link:hover {
  text-decoration: underline;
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

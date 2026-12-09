<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { AlertCircle, CheckCircle2, Eye, EyeOff, FolderOpen, KeyRound } from "lucide-vue-next";
import { confirmPasswordReset } from "../api/auth";
import AuthSplitLayout from "../components/auth/AuthSplitLayout.vue";
import { storageStore } from "../local/storageStore";

const email = ref("");
const recoveryKey = ref("");
const newPassword = ref("");
const confirmPassword = ref("");
const showPassword = ref(false);
const submitting = ref(false);
const errorMessage = ref("");
const successMessage = ref("");

const folderConnected = computed(() => storageStore.isConnected.value);

onMounted(async () => {
  await storageStore.initStorage();
});

async function handleSelectFolder() {
  errorMessage.value = "";
  try {
    if (storageStore.needsReconnect.value) {
      await storageStore.reconnectFolder();
    } else if (storageStore.fsSupported.value) {
      await storageStore.selectLaptopFolder();
    } else {
      await storageStore.useFallbackStorage();
    }
  } catch (err) {
    errorMessage.value = err?.message || "Unable to connect folder.";
  }
}

function validateForm() {
  if (!folderConnected.value) {
    return "Select or reconnect your AdPilot folder first so we can verify your Local Recovery Key.";
  }
  const cleaned = email.value.trim();
  if (!cleaned || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleaned)) {
    return "Please enter a valid email address.";
  }
  if (!recoveryKey.value.trim()) {
    return "Local Recovery Key is required.";
  }
  if (newPassword.value.length < 8 || !/[A-Za-z]/.test(newPassword.value) || !/\d/.test(newPassword.value)) {
    return "New password must be at least 8 characters and include both letters and numbers.";
  }
  if (newPassword.value !== confirmPassword.value) {
    return "Passwords do not match.";
  }
  return "";
}

async function handleSubmit() {
  errorMessage.value = "";
  successMessage.value = "";
  const errText = validateForm();
  if (errText) {
    errorMessage.value = errText;
    return;
  }

  submitting.value = true;
  try {
    const res = await confirmPasswordReset({
      email: email.value.trim(),
      recovery_key: recoveryKey.value.trim(),
      new_password: newPassword.value,
    });
    successMessage.value =
      res?.message || "Password reset locally inside your AdPilot folder.";
    newPassword.value = "";
    confirmPassword.value = "";
    recoveryKey.value = "";
  } catch (err) {
    errorMessage.value = err?.message || "Unable to reset local account password.";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <AuthSplitLayout>
    <div class="form-stack">
      <div class="form-head">
        <h1>Local Account Recovery</h1>
        <p>Reset your password on this device without sending data to any server.</p>
      </div>

      <div class="banner banner-info" role="note">
        <KeyRound :size="16" class="banner-icon info-icon" />
        <div>
          <strong>Offline Recovery Notice</strong>
          <p class="banner-copy">
            AdPilot never uploads accounts or passwords to external servers. Use your AdPilot folder and your saved Local Recovery Key below. If you lost both your local folder/backup and recovery key, encrypted account data cannot be recovered.
          </p>
        </div>
      </div>

      <div class="folder-box">
        <div class="folder-meta">
          <strong>
            {{ folderConnected ? `Connected (${storageStore.storageModeLabel.value})` : "Local Storage Not Connected" }}
          </strong>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="handleSelectFolder">
          <FolderOpen :size="14" />
          <span>{{ folderConnected ? "Use Different Laptop Folder" : "Connect Folder / IndexedDB" }}</span>
        </button>
      </div>

      <div v-if="errorMessage" class="banner banner-error" role="alert">
        <AlertCircle :size="16" class="banner-icon" />
        <span>{{ errorMessage }}</span>
      </div>

      <div v-if="successMessage" class="banner banner-success" role="status">
        <CheckCircle2 :size="16" class="banner-icon success-icon" />
        <span>{{ successMessage }}</span>
      </div>

      <form v-if="!successMessage" class="auth-form" novalidate @submit.prevent="handleSubmit">
        <div class="field-group">
          <label for="forgot-email">Account email</label>
          <input
            id="forgot-email"
            v-model="email"
            type="email"
            class="input auth-input"
            autocomplete="email"
            placeholder="name@company.com"
            required
          />
        </div>

        <div class="field-group">
          <label for="forgot-recovery-key">Local Recovery Key</label>
          <input
            id="forgot-recovery-key"
            v-model="recoveryKey"
            type="text"
            class="input auth-input"
            placeholder="ADPILOT-XXXX-XXXX-XXXX-XXXX"
            required
          />
        </div>

        <div class="field-group">
          <label for="forgot-new-password">New password</label>
          <div class="input-wrap">
            <input
              id="forgot-new-password"
              v-model="newPassword"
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
          <label for="forgot-confirm-password">Confirm new password</label>
          <input
            id="forgot-confirm-password"
            v-model="confirmPassword"
            :type="showPassword ? 'text' : 'password'"
            class="input auth-input"
            autocomplete="new-password"
            placeholder="Re-enter your new password"
            required
          />
        </div>

        <button type="submit" class="btn btn-primary auth-submit-btn" :disabled="submitting">
          {{ submitting ? "Resetting locally..." : "Reset Password Locally" }}
        </button>
      </form>

      <RouterLink v-else to="/login" class="btn btn-primary auth-submit-btn">
        Back to Sign In
      </RouterLink>

      <div class="auth-footer">
        <span>Remembered your password?</span>
        <RouterLink to="/login" class="auth-link">Back to Sign In</RouterLink>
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
  font-size: 0.85rem;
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
  margin: 0.2rem 0 0;
}

.banner-error {
  background-color: #f3f4f6;
  color: #b91c1c;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #dc2626;
}

.banner-success {
  background-color: #f3f4f6;
  color: #111827;
  border: 1px solid #e5e7eb;
  border-left: 3px solid #16a34a;
}

.success-icon {
  color: #16a34a;
}

.folder-box {
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 0.7rem 0.85rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
  font-size: 0.8rem;
}

.btn-sm {
  padding: 0.32rem 0.65rem;
  font-size: 0.78rem;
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

.auth-submit-btn {
  height: 40px;
  width: 100%;
  margin-top: 0.25rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  text-decoration: none;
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

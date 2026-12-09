<script setup>
import { computed, reactive, ref, watch } from "vue";
import { X } from "lucide-vue-next";
import { createCampaign, updateCampaign } from "../../api/campaigns";

const props = defineProps({
  open: {
    type: Boolean,
    default: false,
  },
  campaign: {
    type: Object,
    default: null,
  },
});

const emit = defineEmits(["close", "saved"]);

const submitting = ref(false);
const errorMessage = ref("");

const isEditMode = computed(() => Boolean(props.campaign?.id));

const form = reactive({
  name: "",
  platform_id: 1,
  objective: "conversions",
  status: "draft",
  total_budget: "3000.00",
  daily_budget: "150.00",
  start_date: "2026-12-01",
  end_date: "2026-12-31",
});

function syncFormFromProps() {
  errorMessage.value = "";
  if (props.campaign) {
    form.name = props.campaign.name || "";
    form.platform_id = Number(props.campaign.platform_id || props.campaign.platform?.id || 1);
    form.objective = props.campaign.objective || "conversions";
    form.status = props.campaign.status || "draft";
    form.total_budget = String(props.campaign.total_budget ?? "3000.00");
    form.daily_budget = String(props.campaign.daily_budget ?? "150.00");
    form.start_date = props.campaign.start_date || "2026-12-01";
    form.end_date = props.campaign.end_date || "2026-12-31";
  } else {
    form.name = "";
    form.platform_id = 1;
    form.objective = "conversions";
    form.status = "draft";
    form.total_budget = "3000.00";
    form.daily_budget = "150.00";
    form.start_date = "2026-12-01";
    form.end_date = "2026-12-31";
  }
}

watch(
  () => [props.open, props.campaign],
  ([isOpen]) => {
    if (isOpen) {
      syncFormFromProps();
    }
  },
  { immediate: true }
);

function validateForm() {
  if (!form.name.trim()) {
    return "Campaign name is required.";
  }

  const totalBudget = Number(form.total_budget);
  const dailyBudget = Number(form.daily_budget);

  if (!Number.isFinite(totalBudget) || totalBudget <= 0) {
    return "Total budget must be greater than 0.";
  }
  if (!Number.isFinite(dailyBudget) || dailyBudget <= 0) {
    return "Daily budget must be greater than 0.";
  }
  if (dailyBudget > totalBudget) {
    return "Daily budget must not exceed total budget.";
  }
  if (!form.start_date || !form.end_date) {
    return "Start date and end date are required.";
  }
  if (form.end_date < form.start_date) {
    return "End date must not be earlier than start date.";
  }
  return "";
}

async function handleSubmit() {
  if (submitting.value) return;

  const validationError = validateForm();
  if (validationError) {
    errorMessage.value = validationError;
    return;
  }

  errorMessage.value = "";
  submitting.value = true;

  const payload = {
    name: form.name.trim(),
    platform_id: Number(form.platform_id),
    objective: form.objective,
    status: form.status,
    total_budget: Number(form.total_budget).toFixed(2),
    daily_budget: Number(form.daily_budget).toFixed(2),
    start_date: form.start_date,
    end_date: form.end_date,
  };

  try {
    const savedCampaign = isEditMode.value
      ? await updateCampaign(props.campaign.id, payload)
      : await createCampaign(payload);

    emit("saved", {
      mode: isEditMode.value ? "edit" : "create",
      campaign: savedCampaign,
    });
    emit("close");
  } catch (err) {
    errorMessage.value =
      err instanceof Error
        ? err.message
        : `Failed to ${isEditMode.value ? "update" : "create"} campaign.`;
  } finally {
    submitting.value = false;
  }
}

function handleClose() {
  if (!submitting.value) {
    emit("close");
  }
}
</script>

<template>
  <div v-if="props.open" class="modal-backdrop" @click.self="handleClose">
    <div
      class="modal-card card"
      role="dialog"
      aria-modal="true"
      aria-labelledby="campaign-form-title"
    >
      <div class="modal-header">
        <div>
          <h2 id="campaign-form-title">
            {{ isEditMode ? "Edit Campaign" : "Create Campaign" }}
          </h2>
          <p class="modal-subtitle">
            <template v-if="isEditMode">
              Updating campaign #{{ props.campaign?.id }} in your local account folder
            </template>
            <template v-else>
              Creates an isolated folder and <code>campaign.json</code> on your device
            </template>
          </p>
        </div>
        <button
          type="button"
          class="icon-close"
          aria-label="Close modal"
          :disabled="submitting"
          @click="handleClose"
        >
          <X :size="18" />
        </button>
      </div>

      <form class="modal-form" novalidate @submit.prevent="handleSubmit">
        <div v-if="errorMessage" class="form-error" role="alert">
          {{ errorMessage }}
        </div>

        <label class="field">
          <span>Campaign Name</span>
          <input
            v-model="form.name"
            type="text"
            class="input"
            placeholder="e.g. Winter Search Launch"
            maxlength="150"
            :disabled="submitting"
            required
          />
        </label>

        <div class="field-row">
          <label class="field">
            <span>Platform</span>
            <select v-model="form.platform_id" class="select" :disabled="submitting">
              <option :value="1">Google Ads (ID: 1)</option>
              <option :value="2">Instagram (ID: 2)</option>
              <option :value="3">YouTube (ID: 3)</option>
            </select>
          </label>

          <label class="field">
            <span>Objective</span>
            <select v-model="form.objective" class="select" :disabled="submitting">
              <option value="conversions">Conversions</option>
              <option value="traffic">Traffic</option>
              <option value="awareness">Awareness</option>
            </select>
          </label>
        </div>

        <div class="field-row">
          <label class="field">
            <span>Status</span>
            <select v-model="form.status" class="select" :disabled="submitting">
              <option value="draft">Draft</option>
              <option value="active">Active</option>
              <option value="paused">Paused</option>
              <option value="completed">Completed</option>
            </select>
          </label>

          <label class="field">
            <span>Total Budget ($)</span>
            <input
              v-model="form.total_budget"
              type="number"
              min="0.01"
              step="0.01"
              class="input"
              :disabled="submitting"
              required
            />
          </label>
        </div>

        <div class="field-row">
          <label class="field">
            <span>Daily Budget ($)</span>
            <input
              v-model="form.daily_budget"
              type="number"
              min="0.01"
              step="0.01"
              class="input"
              :disabled="submitting"
              required
            />
          </label>

          <label class="field">
            <span>Start Date</span>
            <input
              v-model="form.start_date"
              type="date"
              class="input"
              :disabled="submitting"
              required
            />
          </label>
        </div>

        <label class="field">
          <span>End Date</span>
          <input
            v-model="form.end_date"
            type="date"
            class="input"
            :disabled="submitting"
            required
          />
        </label>

        <div class="modal-actions">
          <button
            type="button"
            class="btn btn-secondary"
            :disabled="submitting"
            @click="handleClose"
          >
            Cancel
          </button>
          <button type="submit" class="btn btn-primary" :disabled="submitting">
            <template v-if="submitting">
              {{ isEditMode ? "Saving Changes..." : "Creating..." }}
            </template>
            <template v-else>
              {{ isEditMode ? "Save Changes" : "Create Campaign" }}
            </template>
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<style scoped>
.modal-card {
  width: 100%;
  max-width: 540px;
  padding: 1.5rem;
  border-radius: var(--radius-xl);
}

.modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: 1rem;
  margin-bottom: 1.15rem;
  border-bottom: 1px solid var(--border-color);
}

.modal-header h2 {
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--text-primary);
}

.modal-subtitle {
  font-size: 0.79rem;
  color: var(--text-muted);
  margin-top: 0.15rem;
}

.icon-close {
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  border-radius: 6px;
  width: 32px;
  height: 32px;
  display: grid;
  place-items: center;
  cursor: pointer;
  color: var(--text-secondary);
}

.icon-close:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.85rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text-secondary);
  min-width: 0;
}

.field > .input,
.field > .select {
  width: 100%;
  min-width: 0;
}

.form-error {
  background-color: var(--danger-soft);
  color: #b91c1c;
  border-radius: var(--radius-sm);
  padding: 0.65rem 0.85rem;
  font-size: 0.82rem;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.65rem;
  margin-top: 0.5rem;
}

@media (max-width: 560px) {
  .field-row {
    grid-template-columns: 1fr;
  }
}
</style>

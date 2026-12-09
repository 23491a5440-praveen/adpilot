<script setup>
import { reactive, ref, watch } from "vue";
import { X } from "lucide-vue-next";
import { addCampaignMetric } from "../../api/campaigns";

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

const form = reactive({
  recorded_date: new Date().toISOString().slice(0, 10),
  impressions: "2500",
  clicks: "120",
  conversions: "10",
  spend: "140.00",
  revenue: "420.00",
  is_simulated: false,
});

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      errorMessage.value = "";
      form.recorded_date = new Date().toISOString().slice(0, 10);
    }
  }
);

async function handleSubmit() {
  if (submitting.value || !props.campaign?.id) return;
  if (Number(form.impressions) < 0 || Number(form.clicks) < 0 || Number(form.spend) < 0) {
    errorMessage.value = "Metrics cannot contain negative numbers.";
    return;
  }

  submitting.value = true;
  errorMessage.value = "";
  try {
    const entry = await addCampaignMetric(props.campaign.id, {
      recorded_date: form.recorded_date,
      impressions: Number(form.impressions),
      clicks: Number(form.clicks),
      conversions: Number(form.conversions),
      spend: Number(form.spend).toFixed(2),
      revenue: Number(form.revenue).toFixed(2),
      is_simulated: form.is_simulated,
    });
    emit("saved", { campaign: props.campaign, entry });
    emit("close");
  } catch (err) {
    errorMessage.value = err?.message || "Unable to save campaign metric locally.";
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
      aria-labelledby="record-metric-title"
    >
      <div class="modal-header">
        <div>
          <h2 id="record-metric-title">Record Daily Metric</h2>
          <p class="modal-subtitle">
            Saves locally to <code>analytics.json</code> for <strong>{{ props.campaign?.name }}</strong>
          </p>
        </div>
        <button
          type="button"
          class="icon-close"
          aria-label="Close metric dialog"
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
          <span>Recorded Date</span>
          <input v-model="form.recorded_date" type="date" class="input" required />
        </label>

        <div class="field-row">
          <label class="field">
            <span>Impressions</span>
            <input v-model="form.impressions" type="number" min="0" class="input" required />
          </label>
          <label class="field">
            <span>Clicks</span>
            <input v-model="form.clicks" type="number" min="0" class="input" required />
          </label>
        </div>

        <div class="field-row">
          <label class="field">
            <span>Conversions</span>
            <input v-model="form.conversions" type="number" min="0" class="input" required />
          </label>
          <label class="field">
            <span>Spend</span>
            <input v-model="form.spend" type="number" min="0" step="0.01" class="input" required />
          </label>
        </div>

        <label class="field">
          <span>Revenue</span>
          <input v-model="form.revenue" type="number" min="0" step="0.01" class="input" />
        </label>

        <label class="checkbox-row">
          <input v-model="form.is_simulated" type="checkbox" />
          <span>Mark this entry as simulated test data (is_simulated)</span>
        </label>

        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" :disabled="submitting" @click="handleClose">
            Cancel
          </button>
          <button type="submit" class="btn btn-primary" :disabled="submitting">
            {{ submitting ? "Saving..." : "Save Metric Locally" }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>

<style scoped>
.modal-card {
  width: 100%;
  max-width: 500px;
  padding: 1.5rem;
  border-radius: var(--radius-xl);
}

.modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: 1rem;
  margin-bottom: 1rem;
  border-bottom: 1px solid var(--border-color);
}

.modal-header h2 {
  font-size: 1.1rem;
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

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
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
}

.checkbox-row {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.82rem;
  color: var(--text-secondary);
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
  margin-top: 0.4rem;
}
</style>

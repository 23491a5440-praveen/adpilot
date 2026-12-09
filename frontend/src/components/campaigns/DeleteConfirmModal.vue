<script setup>
import { ref, watch } from "vue";
import { AlertTriangle, X } from "lucide-vue-next";
import { deleteCampaign } from "../../api/campaigns";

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

const emit = defineEmits(["close", "deleted"]);

const deleting = ref(false);
const errorMessage = ref("");

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      errorMessage.value = "";
    }
  }
);

async function handleConfirmDelete() {
  if (deleting.value || !props.campaign?.id) return;

  deleting.value = true;
  errorMessage.value = "";

  try {
    await deleteCampaign(props.campaign.id);
    emit("deleted", props.campaign);
    emit("close");
  } catch (err) {
    errorMessage.value =
      err instanceof Error ? err.message : "Failed to delete campaign.";
  } finally {
    deleting.value = false;
  }
}

function handleClose() {
  if (!deleting.value) {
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
      aria-labelledby="delete-campaign-title"
    >
      <div class="modal-header">
        <div class="title-wrap">
          <span class="warn-icon">
            <AlertTriangle :size="20" />
          </span>
          <div>
            <h2 id="delete-campaign-title">Delete Campaign</h2>
            <p class="modal-subtitle">This action cannot be undone.</p>
          </div>
        </div>
        <button
          type="button"
          class="icon-close"
          aria-label="Close confirmation dialog"
          :disabled="deleting"
          @click="handleClose"
        >
          <X :size="18" />
        </button>
      </div>

      <div v-if="errorMessage" class="form-error" role="alert">
        {{ errorMessage }}
      </div>

      <p class="confirm-text">
        Are you sure you want to delete
        <strong>{{ props.campaign?.name }}</strong>?
        Any linked simulated metrics, recommendations, and alerts will also be removed.
      </p>

      <div class="modal-actions">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="deleting"
          @click="handleClose"
        >
          Cancel
        </button>
        <button
          type="button"
          class="btn btn-danger"
          :disabled="deleting"
          @click="handleConfirmDelete"
        >
          {{ deleting ? "Deleting..." : "Delete Campaign" }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal-card {
  width: 100%;
  max-width: 460px;
  padding: 1.5rem;
  border-radius: var(--radius-xl);
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.modal-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.title-wrap {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.warn-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background-color: var(--danger-soft);
  color: var(--danger);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.modal-header h2 {
  font-size: 1.1rem;
  font-weight: 700;
}

.modal-subtitle {
  font-size: 0.8rem;
  color: var(--text-muted);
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

.form-error {
  background-color: var(--danger-soft);
  color: #b91c1c;
  border-radius: var(--radius-sm);
  padding: 0.65rem 0.85rem;
  font-size: 0.82rem;
}

.confirm-text {
  font-size: 0.9rem;
  color: var(--text-secondary);
  line-height: 1.55;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.65rem;
}

.btn-danger {
  background-color: var(--danger);
  color: #ffffff;
}

.btn-danger:hover:not(:disabled) {
  background-color: #b91c1c;
}
</style>

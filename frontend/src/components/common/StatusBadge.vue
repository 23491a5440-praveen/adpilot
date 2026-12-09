<script setup>
import { computed } from "vue";
import { formatStatusLabel } from "../../utils/formatters";

const props = defineProps({
  value: {
    type: String,
    required: true,
  },
});

const badgeClass = computed(() => {
  const normalized = props.value.toLowerCase();
  if (normalized === "active" || normalized === "connected") return "success";
  if (normalized === "paused" || normalized === "warning") return "warning";
  if (normalized === "critical" || normalized === "unreachable") return "danger";
  if (normalized === "completed" || normalized === "info") return "info";
  return "neutral";
});
</script>

<template>
  <span class="status-badge" :class="badgeClass">
    <span class="status-dot" aria-hidden="true" />
    <span>{{ formatStatusLabel(value) }}</span>
  </span>
</template>

<style scoped>
.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.36rem;
  padding: 0.22rem 0.62rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
  white-space: nowrap;
  border: 1px solid transparent;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: currentColor;
  flex-shrink: 0;
}

.status-badge.success {
  background-color: #f3f4f6;
  border-color: var(--border-color);
  color: #15803d;
}

.status-badge.warning {
  background-color: #f3f4f6;
  border-color: var(--border-color);
  color: #b45309;
}

.status-badge.danger {
  background-color: #f3f4f6;
  border-color: var(--border-color);
  color: #b91c1c;
}

.status-badge.info {
  background-color: #f3f4f6;
  border-color: var(--border-color);
  color: #2563eb;
}

.status-badge.neutral {
  background-color: #f3f4f6;
  border-color: var(--border-color);
  color: var(--text-secondary);
}
</style>

<script setup>
import { computed } from "vue";

const props = defineProps({
  label: {
    type: String,
    required: true,
  },
  value: {
    type: [String, Number],
    required: true,
  },
  helper: {
    type: String,
    default: "",
  },
  icon: {
    type: [Object, Function],
    default: null,
  },
  tone: {
    type: String,
    default: "primary",
  },
  emphasis: {
    type: String,
    default: "primary",
    validator: (v) => ["primary", "secondary"].includes(v),
  },
  progressPct: {
    type: Number,
    default: null,
  },
});

const clampedProgress = computed(() => {
  if (props.progressPct === null || props.progressPct === undefined || Number.isNaN(props.progressPct)) {
    return null;
  }
  return Math.max(0, Math.min(100, Number(props.progressPct)));
});
</script>

<template>
  <article class="kpi-card card card-interactive" :class="[`emphasis-${emphasis}`, `tone-${tone}`]">
    <div class="kpi-top">
      <span class="kpi-label">{{ label }}</span>
      <span v-if="icon" class="kpi-icon" :class="tone">
        <component :is="icon" :size="16" :stroke-width="2" />
      </span>
    </div>

    <div class="kpi-value tabular-nums">{{ value }}</div>

    <div v-if="clampedProgress !== null" class="kpi-progress" aria-hidden="true">
      <div class="kpi-progress-fill" :style="{ width: `${clampedProgress}%` }" />
    </div>

    <div v-if="helper" class="kpi-helper">{{ helper }}</div>
  </article>
</template>

<style scoped>
.kpi-card {
  position: relative;
  padding: 1.05rem 1.15rem;
  display: flex;
  flex-direction: column;
  gap: 0.42rem;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  overflow: hidden;
}

.kpi-card.emphasis-primary {
  border-top: 3px solid #2563eb;
}

.kpi-card.emphasis-primary.tone-info,
.kpi-card.emphasis-primary.tone-success {
  border-top-color: #172554;
}

.kpi-card.emphasis-secondary {
  background-color: #ffffff;
  border-top: 1px solid #e5e7eb;
  padding: 0.95rem 1.1rem;
}

.kpi-card:hover {
  transform: translateY(-1px);
  border-color: #d1d5db;
}

.kpi-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.kpi-label {
  font-size: 0.77rem;
  font-weight: 600;
  color: #6b7280;
  letter-spacing: 0.01em;
}

.kpi-icon {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  background-color: #f3f4f6;
  border: 1px solid #e5e7eb;
}

.kpi-icon.primary {
  color: #2563eb;
}

.kpi-icon.success {
  color: #16a34a;
}

.kpi-icon.warning {
  color: #d97706;
}

.kpi-icon.info {
  color: #172554;
}

.kpi-value {
  font-size: 1.55rem;
  font-weight: 700;
  color: #111827;
  letter-spacing: -0.025em;
  line-height: 1.18;
}

.kpi-card.emphasis-secondary .kpi-value {
  font-size: 1.35rem;
}

.kpi-progress {
  height: 5px;
  width: 100%;
  border-radius: 999px;
  background-color: #f3f4f6;
  overflow: hidden;
  margin-top: 0.1rem;
}

.kpi-progress-fill {
  height: 100%;
  border-radius: 999px;
  background-color: #2563eb;
}

.kpi-helper {
  font-size: 0.75rem;
  color: #6b7280;
  line-height: 1.35;
}
</style>

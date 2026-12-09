<script setup>
import { Info } from "lucide-vue-next";

defineProps({
  title: {
    type: String,
    default: "Simulated Demo Data",
  },
  message: {
    type: String,
    required: true,
  },
});
</script>

<template>
  <div class="demo-banner" role="status">
    <span class="demo-icon-wrap" aria-hidden="true">
      <Info :size="16" />
    </span>
    <div class="demo-copy">
      <strong>{{ title }}:</strong>
      <span> {{ message }}</span>
    </div>
  </div>
</template>

<style scoped>
.demo-banner {
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  padding: 0.78rem 1rem;
  border-radius: var(--radius-md);
  background-color: #f3f4f6;
  border: 1px solid var(--border-color);
  border-left: 3px solid var(--primary);
  color: var(--text-primary);
  font-size: 0.835rem;
  line-height: 1.45;
}

.demo-icon-wrap {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background-color: #ffffff;
  border: 1px solid var(--border-color);
  color: var(--primary);
  display: grid;
  place-items: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.demo-copy strong {
  font-weight: 600;
}
</style>

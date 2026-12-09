<script setup>
import { computed } from "vue";

const props = defineProps({
  variant: {
    type: String,
    default: "horizontal",
    validator: (v) => ["icon", "horizontal", "stacked"].includes(v),
  },
  theme: {
    type: String,
    default: "dark",
    validator: (v) => ["dark", "light"].includes(v),
  },
  size: {
    type: String,
    default: "md",
    validator: (v) => ["sm", "md", "lg"].includes(v),
  },
  subtitle: {
    type: String,
    default: "",
  },
});

const iconPx = computed(() => {
  if (props.size === "sm") return 28;
  if (props.size === "lg") return 40;
  return 34;
});
</script>

<template>
  <div
    class="adpilot-logo"
    :class="[`variant-${variant}`, `theme-${theme}`, `size-${size}`]"
  >
    <svg
      :width="iconPx"
      :height="iconPx"
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      class="logo-mark"
      aria-hidden="true"
    >
      <rect width="36" height="36" rx="8" fill="#172554" />
      <path
        d="M18 7.5L27.5 28H22.8L18 17.2L13.2 28H8.5L18 7.5Z"
        fill="#FFFFFF"
      />
      <path
        d="M13.5 22.8H22.5L23.6 25.6H12.4L13.5 22.8Z"
        fill="#2563EB"
      />
    </svg>

    <div v-if="variant !== 'icon'" class="logo-text">
      <span class="wordmark">
        <span class="word-ad">Ad</span><span class="word-pilot">Pilot</span>
      </span>
      <span v-if="subtitle" class="logo-subtitle">{{ subtitle }}</span>
    </div>
  </div>
</template>

<style scoped>
.adpilot-logo {
  display: inline-flex;
  align-items: center;
  gap: 0.625rem;
  user-select: none;
}

.adpilot-logo.variant-stacked {
  flex-direction: column;
  text-align: center;
  gap: 0.5rem;
}

.logo-mark {
  flex-shrink: 0;
  display: block;
}

.logo-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
}

.wordmark {
  font-weight: 700;
  letter-spacing: -0.025em;
  display: inline-flex;
  align-items: baseline;
}

.size-sm .wordmark {
  font-size: 1rem;
}

.size-md .wordmark {
  font-size: 1.15rem;
}

.size-lg .wordmark {
  font-size: 1.35rem;
}

.theme-dark .word-ad {
  color: #ffffff;
}

.theme-dark .word-pilot {
  color: #ffffff;
  font-weight: 600;
}

.theme-light .word-ad {
  color: #172554;
}

.theme-light .word-pilot {
  color: #2563eb;
}

.logo-subtitle {
  font-size: 0.7rem;
  font-weight: 500;
  margin-top: 0.12rem;
}

.theme-dark .logo-subtitle {
  color: #f3f4f6;
  opacity: 0.85;
}

.theme-light .logo-subtitle {
  color: #6b7280;
}
</style>

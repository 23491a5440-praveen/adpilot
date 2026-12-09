<script setup>
import { computed } from "vue";
import {
  Bell,
  FileBarChart2,
  LayoutGrid,
  LineChart,
  Megaphone,
  Settings2,
  SlidersHorizontal,
  X,
} from "lucide-vue-next";
import { authStore } from "../../stores/auth";
import AdPilotLogo from "../common/AdPilotLogo.vue";

defineProps({
  isOpen: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["close"]);

const primaryNav = [
  { to: "/", label: "Overview", icon: LayoutGrid },
  { to: "/campaigns", label: "Campaigns", icon: Megaphone },
  { to: "/analytics", label: "Analytics", icon: LineChart },
  { to: "/optimizer", label: "Budget Optimizer", icon: SlidersHorizontal },
];

const operationsNav = [
  { to: "/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/alerts", label: "Alerts", icon: Bell },
  { to: "/settings", label: "Settings", icon: Settings2 },
];

const displayName = computed(() => authStore.currentUser.value?.full_name || "AdPilot User");
const displayEmail = computed(() => authStore.currentUser.value?.email || "Authenticated session");
const initials = computed(() => authStore.userInitials.value);
</script>

<template>
  <div v-if="isOpen" class="sidebar-backdrop" @click="emit('close')" />

  <aside class="sidebar" :class="{ open: isOpen }" aria-label="Primary Navigation">
    <div class="sidebar-header">
      <RouterLink to="/" class="brand-link" @click="emit('close')">
        <AdPilotLogo
          variant="horizontal"
          theme="dark"
          size="md"
          subtitle="AdTech Intelligence"
        />
      </RouterLink>

      <button
        type="button"
        class="close-btn"
        aria-label="Close navigation menu"
        @click="emit('close')"
      >
        <X :size="18" />
      </button>
    </div>

    <div class="nav-scroll">
      <div class="nav-section">
        <div class="nav-section-label">Workspace</div>
        <nav class="nav-list">
          <RouterLink
            v-for="item in primaryNav"
            :key="item.to"
            :to="item.to"
            class="nav-link"
            exact-active-class="active"
            @click="emit('close')"
          >
            <span class="nav-icon-badge" aria-hidden="true">
              <component :is="item.icon" :size="16" :stroke-width="2" class="nav-icon" />
            </span>
            <span class="nav-label">{{ item.label }}</span>
          </RouterLink>
        </nav>
      </div>

      <div class="nav-section">
        <div class="nav-section-label">Operations</div>
        <nav class="nav-list">
          <RouterLink
            v-for="item in operationsNav"
            :key="item.to"
            :to="item.to"
            class="nav-link"
            exact-active-class="active"
            @click="emit('close')"
          >
            <span class="nav-icon-badge" aria-hidden="true">
              <component :is="item.icon" :size="16" :stroke-width="2" class="nav-icon" />
            </span>
            <span class="nav-label">{{ item.label }}</span>
          </RouterLink>
        </nav>
      </div>
    </div>

    <div class="sidebar-footer">
      <div class="sidebar-user">
        <span class="user-avatar">{{ initials }}</span>
        <div class="user-meta">
          <div class="user-name">{{ displayName }}</div>
          <div class="user-email">{{ displayEmail }}</div>
        </div>
      </div>

      <div class="sim-pill">
        <span class="sim-dot" aria-hidden="true" />
        <span>Local-First Device Storage</span>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.sidebar-backdrop {
  display: none;
}

.sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  flex: 0 0 260px;
  width: 260px;
  background-color: #172554;
  color: #ffffff;
  display: flex;
  flex-direction: column;
  border-right: 1px solid #1e3a8a;
  z-index: 40;
  transition: transform 200ms ease;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.15rem 1.1rem;
  border-bottom: 1px solid #1e3a8a;
}

.brand-link {
  text-decoration: none;
  color: #ffffff;
  display: inline-flex;
  align-items: center;
}

.close-btn {
  display: none;
  background: transparent;
  border: 1px solid #2563eb;
  border-radius: 7px;
  color: #ffffff;
  cursor: pointer;
  padding: 0.3rem;
}

.close-btn:hover {
  background-color: #1e3a8a;
}

.nav-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 1.1rem 0.8rem;
  display: flex;
  flex-direction: column;
  gap: 1.35rem;
}

.nav-section {
  display: flex;
  flex-direction: column;
  gap: 0.42rem;
}

.nav-section-label {
  padding: 0 0.7rem;
  font-size: 0.69rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: #f3f4f6;
  opacity: 0.72;
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.nav-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.52rem 0.72rem;
  border-radius: 9px;
  color: #f3f4f6;
  text-decoration: none;
  font-size: 0.865rem;
  font-weight: 500;
  transition: background-color 150ms ease, color 150ms ease;
}

.nav-icon-badge {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background-color: #1e3a8a;
  color: #ffffff;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  transition: background-color 150ms ease, color 150ms ease;
}

.nav-link:hover {
  background-color: #1e3a8a;
  color: #ffffff;
}

.nav-link:hover .nav-icon-badge {
  background-color: #2563eb;
}

.nav-link.active {
  background-color: #2563eb;
  color: #ffffff;
  font-weight: 600;
}

.nav-link.active::before {
  content: "";
  position: absolute;
  left: -0.8rem;
  top: 7px;
  bottom: 7px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background-color: #ffffff;
}

.nav-link.active .nav-icon-badge {
  background-color: #172554;
  color: #ffffff;
}

.nav-icon {
  flex-shrink: 0;
  color: currentColor;
}

.nav-label {
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-footer {
  padding: 0.9rem;
  border-top: 1px solid #1e3a8a;
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.sidebar-user {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.58rem 0.65rem;
  border-radius: 9px;
  background-color: #1e3a8a;
  border: 1px solid #2563eb;
}

.user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background-color: #2563eb;
  color: #ffffff;
  font-size: 0.76rem;
  font-weight: 700;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.user-meta {
  min-width: 0;
}

.user-name {
  font-size: 0.81rem;
  font-weight: 600;
  color: #ffffff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.user-email {
  font-size: 0.71rem;
  color: #f3f4f6;
  opacity: 0.85;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sim-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.48rem;
  padding: 0.4rem 0.68rem;
  border-radius: 7px;
  background-color: #1e3a8a;
  color: #ffffff;
  font-size: 0.72rem;
  font-weight: 600;
}

.sim-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background-color: #2563eb;
  flex-shrink: 0;
}

@media (max-width: 960px) {
  .sidebar-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    background: rgba(17, 24, 39, 0.5);
    z-index: 35;
  }

  .sidebar {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    height: 100vh;
    transform: translateX(-100%);
  }

  .sidebar.open {
    transform: translateX(0);
  }

  .close-btn {
    display: grid;
    place-items: center;
  }
}
</style>

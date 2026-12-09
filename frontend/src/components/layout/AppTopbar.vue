<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Bell, LogOut, Menu, Search } from "lucide-vue-next";
import { logoutUser } from "../../api/auth";
import { authStore } from "../../stores/auth";
import AdPilotLogo from "../common/AdPilotLogo.vue";

defineProps({
  title: {
    type: String,
    default: "Overview",
  },
  subtitle: {
    type: String,
    default: "",
  },
});

const emit = defineEmits(["toggle-sidebar"]);

const router = useRouter();
const loggingOut = ref(false);
const quickSearch = ref("");

const displayName = computed(() => authStore.currentUser.value?.full_name || "AdPilot User");
const displayEmail = computed(() => authStore.currentUser.value?.email || "Authenticated session");
const initials = computed(() => authStore.userInitials.value);

async function handleQuickSearch() {
  const term = quickSearch.value.trim();
  if (!router) return;
  await router.push({
    path: "/campaigns",
    query: term ? { search: term } : {},
  });
}

async function handleLogout() {
  if (loggingOut.value) return;
  loggingOut.value = true;
  try {
    await logoutUser();
  } catch {
    // Clear local session even if backend token already expired.
  } finally {
    authStore.clearSession("");
    loggingOut.value = false;
    if (router) {
      await router.push("/login");
    }
  }
}
</script>

<template>
  <header class="topbar">
    <div class="topbar-left">
      <button
        type="button"
        class="menu-btn"
        aria-label="Open navigation menu"
        @click="emit('toggle-sidebar')"
      >
        <Menu :size="18" />
      </button>

      <RouterLink to="/" class="mobile-brand-mark" aria-label="AdPilot Home">
        <AdPilotLogo variant="icon" theme="light" size="sm" />
      </RouterLink>

      <div class="title-block">
        <h1 class="page-title">{{ title }}</h1>
        <p v-if="subtitle" class="page-subtitle">{{ subtitle }}</p>
      </div>
    </div>

    <div class="topbar-right">
      <form class="search-box" role="search" @submit.prevent="handleQuickSearch">
        <Search :size="15" class="search-icon" />
        <input
          v-model="quickSearch"
          type="search"
          class="search-input"
          placeholder="Search campaigns..."
          aria-label="Search campaigns"
        />
      </form>

      <RouterLink to="/alerts" class="icon-btn" aria-label="View alerts" title="Alerts">
        <Bell :size="17" />
        <span class="dot" aria-hidden="true" />
      </RouterLink>

      <div class="profile-chip">
        <span class="avatar">{{ initials }}</span>
        <div class="profile-meta">
          <div class="profile-name">{{ displayName }}</div>
          <div class="profile-role">{{ displayEmail }}</div>
        </div>
      </div>

      <button
        type="button"
        class="logout-btn"
        aria-label="Sign out"
        :disabled="loggingOut"
        @click="handleLogout"
      >
        <LogOut :size="15" />
        <span class="logout-label">{{ loggingOut ? "Signing out..." : "Sign out" }}</span>
      </button>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  background-color: #ffffff;
  border-bottom: 1px solid #e5e7eb;
  padding: 0.85rem 2rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.85rem 1rem;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  min-width: 0;
  flex: 1 1 240px;
}

.mobile-brand-mark {
  display: none;
  text-decoration: none;
  flex-shrink: 0;
}

.title-block {
  min-width: 0;
}

.menu-btn {
  display: none;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  background: #ffffff;
  color: #111827;
  cursor: pointer;
  flex-shrink: 0;
}

.menu-btn:hover {
  background-color: #f3f4f6;
}

.page-title {
  font-size: 1.15rem;
  font-weight: 700;
  color: #111827;
  letter-spacing: -0.015em;
  line-height: 1.25;
}

.page-subtitle {
  font-size: 0.79rem;
  color: #6b7280;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-shrink: 0;
}

.search-box {
  position: relative;
  display: flex;
  align-items: center;
}

.search-icon {
  position: absolute;
  left: 0.72rem;
  color: #6b7280;
  pointer-events: none;
}

.search-input {
  width: 220px;
  height: 36px;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background-color: #f3f4f6;
  padding: 0 0.75rem 0 2.1rem;
  font-size: 0.84rem;
  color: #111827;
  transition: border-color 150ms ease, background-color 150ms ease, box-shadow 150ms ease, width 150ms ease;
}

.search-input:focus {
  outline: none;
  width: 250px;
  border-color: #2563eb;
  background-color: #ffffff;
  box-shadow: 0 0 0 2px #bfdbfe;
}

.icon-btn {
  position: relative;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  background-color: #ffffff;
  color: #374151;
  display: grid;
  place-items: center;
  text-decoration: none;
  transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease;
}

.icon-btn:hover {
  background-color: #f3f4f6;
  border-color: #d1d5db;
  color: #111827;
}

.dot {
  position: absolute;
  top: 7px;
  right: 8px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: #2563eb;
}

.profile-chip {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding-left: 0.75rem;
  border-left: 1px solid #e5e7eb;
}

.avatar {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background-color: #172554;
  color: #ffffff;
  font-size: 0.76rem;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.profile-name {
  font-size: 0.8125rem;
  font-weight: 600;
  color: #111827;
  line-height: 1.2;
}

.profile-role {
  font-size: 0.71rem;
  color: #6b7280;
  max-width: 170px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.logout-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 36px;
  padding: 0 0.75rem;
  border-radius: 8px;
  border: 1px solid #e5e7eb;
  background-color: #ffffff;
  color: #111827;
  font-size: 0.8125rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease;
}

.logout-btn:hover:not(:disabled) {
  background-color: #f3f4f6;
  border-color: #dc2626;
  color: #dc2626;
}

.logout-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (max-width: 1180px) {
  .search-box {
    display: none;
  }
}

@media (max-width: 960px) {
  .topbar {
    padding: 0.8rem 1.2rem;
  }

  .menu-btn {
    display: inline-flex;
  }

  .mobile-brand-mark {
    display: inline-flex;
  }

  .page-subtitle {
    display: none;
  }
}

@media (max-width: 600px) {
  .profile-chip {
    display: none;
  }

  .logout-label {
    display: none;
  }

  .logout-btn {
    padding: 0 0.55rem;
  }
}
</style>

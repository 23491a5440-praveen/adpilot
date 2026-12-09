<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import { authStore } from "../../stores/auth";
import { storageStore } from "../../local/storageStore";
import LocalStorageGuard from "../local/LocalStorageGuard.vue";
import AppSidebar from "./AppSidebar.vue";
import AppTopbar from "./AppTopbar.vue";

const route = useRoute();
const sidebarOpen = ref(false);
const unlockEpoch = ref(0);

const pageTitle = computed(() => route.meta?.title || "AdPilot");
const pageSubtitle = computed(() => route.meta?.subtitle || "");
const canRenderWorkspace = computed(
  () =>
    !authStore.isAuthenticated.value ||
    (storageStore.isConnected.value && storageStore.state.unlocked)
);

function handleWorkspaceUnlocked() {
  unlockEpoch.value += 1;
}
</script>

<template>
  <div class="app-shell">
    <AppSidebar :is-open="sidebarOpen" @close="sidebarOpen = false" />

    <div class="main-column">
      <AppTopbar
        :title="pageTitle"
        :subtitle="pageSubtitle"
        @toggle-sidebar="sidebarOpen = !sidebarOpen"
      />

      <main class="main-content">
        <div class="content-inner">
          <LocalStorageGuard @unlocked="handleWorkspaceUnlocked" />
          <div v-if="canRenderWorkspace" :key="unlockEpoch">
            <slot />
          </div>
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
  width: 100%;
  display: flex;
  align-items: stretch;
  background-color: #ffffff;
}

.main-column {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background-color: #ffffff;
}

.main-content {
  flex: 1 1 auto;
  min-width: 0;
  padding: 1.75rem 2rem;
  background-color: #ffffff;
}

.content-inner {
  width: 100%;
  max-width: 1320px;
  margin: 0 auto;
  min-width: 0;
}

@media (max-width: 960px) {
  .main-content {
    padding: 1.15rem;
  }
}
</style>

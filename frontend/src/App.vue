<script setup>
import { computed, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import { getCurrentUser } from "./api/auth";
import { fetchSettings } from "./api/settings";
import MainLayout from "./components/layout/MainLayout.vue";
import { authStore } from "./stores/auth";
import { storageStore } from "./local/storageStore";
import { applyDisplayPreferences } from "./utils/formatters";

const route = useRoute();
const isPublicRoute = computed(() => Boolean(route?.meta?.public));

async function syncAuthenticatedContext() {
  if (!storageStore.state.initialized) {
    await storageStore.initStorage();
  }
  if (!authStore.isAuthenticated.value || !storageStore.isConnected.value || !storageStore.state.unlocked) {
    return;
  }
  try {
    const [user, settings] = await Promise.all([
      getCurrentUser(),
      fetchSettings().catch(() => null),
    ]);
    if (user) {
      authStore.setUser(user);
    }
    if (settings?.preferences) {
      applyDisplayPreferences(settings.preferences);
    }
  } catch {
    // Non-blocking fallback while folder permission or unlock prompt is shown.
  }
}

onMounted(() => {
  syncAuthenticatedContext();
});

watch(
  () => authStore.isAuthenticated.value,
  (authenticated) => {
    if (authenticated) {
      syncAuthenticatedContext();
    }
  }
);
</script>

<template>
  <RouterView v-if="isPublicRoute" />
  <MainLayout v-else>
    <RouterView />
  </MainLayout>
</template>

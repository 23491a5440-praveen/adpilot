<script setup>
import AdPilotLogo from "../common/AdPilotLogo.vue";
</script>

<template>
  <main class="auth-page">
    <div class="auth-container">
      <div class="auth-logo-wrap">
        <AdPilotLogo variant="horizontal" theme="light" size="md" />
      </div>

      <section class="auth-card">
        <slot />
      </section>
    </div>
  </main>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  background-color: #f3f4f6;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2rem 1rem;
}

.auth-container {
  width: 100%;
  max-width: 400px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1.35rem;
}

.auth-logo-wrap {
  display: flex;
  justify-content: center;
}

.auth-card {
  width: 100%;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  box-shadow: 0 2px 10px rgba(17, 24, 39, 0.05);
  padding: 2rem 1.85rem;
}

@media (max-width: 480px) {
  .auth-card {
    padding: 1.65rem 1.35rem;
  }
}
</style>

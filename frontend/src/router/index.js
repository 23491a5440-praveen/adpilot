import { createRouter, createWebHistory } from "vue-router";

import { authStore } from "../stores/auth";
import DashboardView from "../views/DashboardView.vue";
import CampaignsView from "../views/CampaignsView.vue";
import AnalyticsView from "../views/AnalyticsView.vue";
import OptimizerView from "../views/OptimizerView.vue";
import ReportsView from "../views/ReportsView.vue";
import AlertsView from "../views/AlertsView.vue";
import SettingsView from "../views/SettingsView.vue";
import LoginView from "../views/LoginView.vue";
import RegisterView from "../views/RegisterView.vue";
import ForgotPasswordView from "../views/ForgotPasswordView.vue";
import ResetPasswordView from "../views/ResetPasswordView.vue";

export const routes = [
  {
    path: "/login",
    name: "login",
    component: LoginView,
    meta: {
      public: true,
      guestOnly: true,
      title: "Sign In",
    },
  },
  {
    path: "/register",
    name: "register",
    component: RegisterView,
    meta: {
      public: true,
      guestOnly: true,
      title: "Create Account",
    },
  },
  {
    path: "/forgot-password",
    name: "forgot-password",
    component: ForgotPasswordView,
    meta: {
      public: true,
      guestOnly: true,
      title: "Forgot Password",
    },
  },
  {
    path: "/reset-password",
    name: "reset-password",
    component: ResetPasswordView,
    meta: {
      public: true,
      title: "Reset Password",
    },
  },
  {
    path: "/",
    name: "overview",
    component: DashboardView,
    meta: {
      title: "Overview",
      subtitle: "Cross-platform campaign performance & budget summary",
    },
  },
  {
    path: "/campaigns",
    name: "campaigns",
    component: CampaignsView,
    meta: {
      title: "Campaigns",
      subtitle: "Create, filter, and manage advertising campaigns",
    },
  },
  {
    path: "/analytics",
    name: "analytics",
    component: AnalyticsView,
    meta: {
      title: "Analytics",
      subtitle: "Cross-channel performance comparisons and efficiency metrics",
    },
  },
  {
    path: "/optimizer",
    name: "optimizer",
    component: OptimizerView,
    meta: {
      title: "Budget Optimizer",
      subtitle: "Transparent rule-based budget allocation recommendations",
    },
  },
  {
    path: "/reports",
    name: "reports",
    component: ReportsView,
    meta: {
      title: "Reports",
      subtitle: "Campaign, platform, and spending reports with CSV export",
    },
  },
  {
    path: "/alerts",
    name: "alerts",
    component: AlertsView,
    meta: {
      title: "Alerts",
      subtitle: "Overspend warnings and performance threshold notifications",
    },
  },
  {
    path: "/settings",
    name: "settings",
    component: SettingsView,
    meta: {
      title: "Settings",
      subtitle: "System connectivity, optimization thresholds, and workspace info",
    },
  },
  {
    path: "/:pathMatch(.*)*",
    redirect: () => (authStore.isAuthenticated.value ? { path: "/" } : { path: "/login" }),
  },
];

export function attachAuthGuards(routerInstance) {
  routerInstance.beforeEach((to) => {
    const authenticated = authStore.isAuthenticated.value;
    if (!to.meta?.public && !authenticated) {
      return {
        path: "/login",
        query: to.fullPath && to.fullPath !== "/" ? { redirect: to.fullPath } : {},
      };
    }
    if (to.meta?.guestOnly && authenticated) {
      return { path: "/" };
    }
    return true;
  });

  authStore.setUnauthorizedHandler(() => {
    const current = routerInstance.currentRoute.value;
    if (current?.meta?.public) {
      return;
    }
    const query = { expired: "1" };
    if (current?.fullPath && current.fullPath !== "/" && !current.fullPath.startsWith("/login")) {
      query.redirect = current.fullPath;
    }
    routerInstance.push({ path: "/login", query });
  });

  return routerInstance;
}

const router = attachAuthGuards(
  createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes,
  })
);

export default router;

/**
 * Reactive authentication store backed by localStorage session persistence.
 */

import { computed, reactive } from "vue";

const TOKEN_STORAGE_KEY = "adpilot_access_token";
const USER_STORAGE_KEY = "adpilot_auth_user";

function safeStorageGet(key) {
  try {
    return typeof localStorage !== "undefined" ? localStorage.getItem(key) : null;
  } catch {
    return null;
  }
}

function safeStorageSet(key, value) {
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(key, value);
    }
  } catch {
    // Ignore storage quota or restricted-mode errors cleanly.
  }
}

function safeStorageRemove(key) {
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage access errors cleanly.
  }
}

function readStoredUser() {
  const raw = safeStorageGet(USER_STORAGE_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    safeStorageRemove(USER_STORAGE_KEY);
    return null;
  }
}

const state = reactive({
  token: safeStorageGet(TOKEN_STORAGE_KEY),
  user: readStoredUser(),
  sessionNotice: "",
  initialized: true,
});

let unauthorizedHandler = null;

export const authStore = {
  state,

  isAuthenticated: computed(() => Boolean(state.token)),

  currentUser: computed(() => state.user),

  userInitials: computed(() => {
    const name = (state.user?.full_name || "").trim();
    if (!name) return "AP";
    const parts = name.split(/\s+/).filter(Boolean);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }),

  getToken() {
    return state.token;
  },

  setSession(authPayload) {
    if (!authPayload?.access_token) return;
    state.token = authPayload.access_token;
    state.user = authPayload.user || null;
    state.sessionNotice = "";
    safeStorageSet(TOKEN_STORAGE_KEY, authPayload.access_token);
    if (authPayload.user) {
      safeStorageSet(USER_STORAGE_KEY, JSON.stringify(authPayload.user));
    } else {
      safeStorageRemove(USER_STORAGE_KEY);
    }
  },

  setUser(user) {
    state.user = user || null;
    if (user) {
      safeStorageSet(USER_STORAGE_KEY, JSON.stringify(user));
    } else {
      safeStorageRemove(USER_STORAGE_KEY);
    }
  },

  clearSession(notice = "") {
    state.token = null;
    state.user = null;
    state.sessionNotice = notice;
    safeStorageRemove(TOKEN_STORAGE_KEY);
    safeStorageRemove(USER_STORAGE_KEY);
  },

  clearNotice() {
    state.sessionNotice = "";
  },

  setUnauthorizedHandler(handler) {
    unauthorizedHandler = handler;
  },

  handleUnauthorized(message = "Your session has expired. Please sign in again.") {
    const hadSession = Boolean(state.token);
    this.clearSession(message);
    if (typeof unauthorizedHandler === "function") {
      unauthorizedHandler(hadSession, message);
    }
  },

  syncFromStorage() {
    state.token = safeStorageGet(TOKEN_STORAGE_KEY);
    state.user = readStoredUser();
  },
};

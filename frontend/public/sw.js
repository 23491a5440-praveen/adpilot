/**
 * AdPilot App-Shell-Only Service Worker (Stage 9E).
 *
 * Security & privacy rules:
 * - Caches static application shell assets ONLY (HTML, JS, CSS, SVG icons, fonts).
 * - Never caches API endpoints, JSON account files, passwords, keys, or backups.
 * - Updates delete only old "adpilot-shell-*" CacheStorage buckets and never
 *   touch IndexedDB, OPFS, FileSystem handles, sessionStorage, or localStorage.
 */

const CACHE_PREFIX = "adpilot-shell-";
const CACHE_NAME = `${CACHE_PREFIX}v1`;
const SHELL_PRECACHE_URLS = ["./", "./index.html", "./favicon.svg"];

const SENSITIVE_PATH_PATTERNS = [
  "/api/",
  ".adpilot.json",
  "account.json",
  "profile.json",
  "settings.json",
  "campaign.json",
  "analytics.json",
  "budget.json",
  "alerts.json",
  "registry.json",
  "workspace.json",
];

function isCacheableStaticRequest(request) {
  if (!request || request.method !== "GET") return false;
  let url;
  try {
    url = new URL(request.url);
  } catch {
    return false;
  }
  if (url.origin !== self.location.origin) return false;
  if (url.protocol !== "http:" && url.protocol !== "https:") return false;

  const lowerPath = url.pathname.toLowerCase();
  if (SENSITIVE_PATH_PATTERNS.some((p) => lowerPath.includes(p))) {
    return false;
  }

  if (request.mode === "navigate") return true;
  if (lowerPath.endsWith(".html") || lowerPath.endsWith(".svg")) return true;
  if (lowerPath.includes("/assets/")) return true;
  if (["script", "style", "font", "image"].includes(request.destination)) return true;
  return false;
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(SHELL_PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k.startsWith(CACHE_PREFIX) && k !== CACHE_NAME)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (!isCacheableStaticRequest(request)) {
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok && response.type === "basic") {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("./index.html", copy));
          }
          return response;
        })
        .catch(async () => {
          const cachedShell =
            (await caches.match("./index.html")) || (await caches.match("./"));
          return (
            cachedShell ||
            new Response("AdPilot app shell is not cached offline yet.", {
              status: 503,
              statusText: "Service Unavailable",
            })
          );
        })
    );
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) {
        return cached;
      }
      return fetch(request).then((response) => {
        if (response && response.ok && response.type === "basic") {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      });
    })
  );
});

import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// Prevent Vitest's dependency preflight from walking above frontend/ into sandbox-restricted parent directories
// when jsdom is already present locally in frontend/node_modules/jsdom.
if (
  fs.existsSync(path.resolve(import.meta.dirname, "node_modules/jsdom/package.json")) &&
  !process.env.VITEST_SKIP_INSTALL_CHECKS
) {
  process.env.VITEST_SKIP_INSTALL_CHECKS = "1";
}

export default defineConfig({
  base: process.env.VITE_BASE_PATH || "/",
  plugins: [vue()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    host: "0.0.0.0",
    port: 5173,
  },
  test: {
    environment: "jsdom",
  },
});

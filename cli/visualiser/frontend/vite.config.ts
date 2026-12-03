import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";
import { BOOT_SCRIPT_SOURCE } from "./src/api/storage-keys";

function bootThemePlugin(): Plugin {
  return {
    name: "ac-boot-theme",
    transformIndexHtml: {
      order: "pre",
      handler: (html) =>
        html.replace(
          /<head([^>]*)>/,
          `<head$1>\n    <script>${BOOT_SCRIPT_SOURCE}</script>`,
        ),
    },
  };
}

/**
 * Resolve the dev API port in this order:
 *   1. `VISUALISER_API_PORT` env var (explicit override).
 *   2. `VISUALISER_INFO_PATH` env var → read `{ port }` from that JSON file.
 *   3. Give up and fall back to port 0 (ECONNREFUSED loudly).
 */
function resolveApiPort(): number {
  const fromEnv = process.env.VISUALISER_API_PORT;
  if (fromEnv && Number.isFinite(Number(fromEnv))) return Number(fromEnv);

  const infoPath = process.env.VISUALISER_INFO_PATH;
  if (infoPath) {
    try {
      const info = JSON.parse(readFileSync(infoPath, "utf-8")) as {
        port?: number;
      };
      if (typeof info.port === "number") return info.port;
    } catch (err) {
      console.warn(
        `[vite.config] Failed to read port from VISUALISER_INFO_PATH=${infoPath}:`,
        err,
      );
    }
  }

  console.warn(
    "[vite.config] Dev API port not resolved — set VISUALISER_API_PORT=<port> " +
      "or VISUALISER_INFO_PATH=<path to server-info.json> before `npm run dev`. " +
      "Falling back to port 0, which will ECONNREFUSED loudly.",
  );
  return 0;
}

const apiPort = resolveApiPort();

export default defineConfig({
  plugins: [bootThemePlugin(), react()],
  build: {
    manifest: true,
  },
  server: {
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${apiPort}`,
        changeOrigin: true,
      },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: true,
    restoreMocks: true,
    // These timeouts catch hangs; they are not latency budgets. Vitest sizes
    // its worker pool to the CPU count, and `mise run` schedules this suite
    // alongside cargo builds and the Python suites, so a synchronous render
    // that takes ~100ms idle has been measured past the 5s default. A real
    // hang still fails, 30s later.
    testTimeout: 30_000,
    hookTimeout: 30_000,
    exclude: [
      "**/node_modules/**",
      "**/e2e/**",
      // Everything under tests/ is Playwright (visual-regression screenshots,
      // resolved-styles computed-style specs, and their shared lib/ helpers) —
      // Vitest unit tests live under src/. Excluding the whole tree keeps a
      // future Playwright spec dir from being collected here by mistake.
      "**/tests/**",
    ],
  },
});

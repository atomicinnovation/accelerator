import { defineConfig } from "@playwright/test";
import { required } from "./e2e/required-environment";

// Visual-regression screenshot specs run only here, inside the pinned Playwright
// Linux image. The Rust server runs on the host; this config reaches it via
// BASE_URL. channel and locale come from the single shared source
// (tasks/shared/playwright.py) via env, never hardcoded here — see that module.
export default defineConfig({
  testDir: "./tests/visual-regression",
  snapshotDir: "./tests/visual-regression/__screenshots__",
  // Single canonical baseline — no {platform} token; rendering is always the
  // pinned container.
  snapshotPathTemplate:
    "{snapshotDir}/{testFileName}-snapshots/{arg}{-projectName}{ext}",
  globalSetup: "./e2e/docker-global-setup.ts",
  globalTeardown: "./e2e/docker-global-teardown.ts",
  timeout: 30_000,
  retries: 1,
  workers: 1,
  use: {
    baseURL: required("BASE_URL"),
    channel: required("CHROMIUM_CHANNEL"),
    locale: required("PLAYWRIGHT_LOCALE"),
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "visual-regression",
      use: { browserName: "chromium" },
    },
  ],
});

import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests: a real browser against the whole stack (Next.js production build,
 * FastAPI, Celery worker, PostgreSQL, Redis, Docling). The AI and the embeddings use the
 * mock providers, so no key is needed and every run is the same.
 *
 * The stack is started outside Playwright (CI job "e2e", or scripts/demo.ps1 -Local with
 * AI_PROVIDER=mock locally); E2E_BASE_URL points at the web app.
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? [["github"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    locale: "en-US",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});

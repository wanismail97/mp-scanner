import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests against a running backend (API + scheduler + worker with the mock connector).
 * Create the test user first: see README "Web dashboard". Credentials come from MPS_E2E_EMAIL /
 * MPS_E2E_PASSWORD.
 */
export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.MPS_E2E_BASE_URL ?? "http://localhost:3000",
    trace: "off",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: process.env.MPS_E2E_BASE_URL
    ? undefined
    : {
        command: "npm run dev",
        url: "http://localhost:3000/login",
        reuseExistingServer: true,
        timeout: 60_000,
      },
});

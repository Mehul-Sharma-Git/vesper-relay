import { defineConfig, devices } from "@playwright/test";

// Journeys run against the built app (`vite build` then `vite preview`), as the vite-app skill
// says. The browser comes from the Vesper sandbox image (PLAYWRIGHT_BROWSERS_PATH), so
// @playwright/test is pinned to the image's Playwright version.
const port = "4173";

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  reporter: "list",
  use: { baseURL: `http://localhost:${port}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: `vite build && vite preview --port ${port} --strictPort`,
    url: `http://localhost:${port}`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});

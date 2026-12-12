import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: process.env.EIRADAR_TEST_URL ?? "http://localhost:3000",
    browserName: "chromium",
    launchOptions: { executablePath: process.env.EIRADAR_CHROMIUM || undefined },
    trace: "retain-on-failure",
    viewport: { width: 1440, height: 900 },
  },
});

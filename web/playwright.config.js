import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 100000,
  expect: { timeout: 20000 },
  use: {
    baseURL: process.env.E2E_URL || "http://127.0.0.1:5173",
    viewport: { width: 1440, height: 1010 },
    launchOptions: { executablePath: process.env.CHROMIUM_PATH || undefined },
  },
  reporter: "list",
});

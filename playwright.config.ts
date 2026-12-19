import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  testIgnore:
    process.env.E2E_PROVIDER === "test" ? [] : ["**/acceptance.spec.ts"],
  timeout: 45000,
  workers: 1,
  use: {
    baseURL: process.env.E2E_ORIGIN || "http://localhost:8080",
    locale: "zh-CN",
    screenshot: "only-on-failure",
  },
  reporter: "line",
});

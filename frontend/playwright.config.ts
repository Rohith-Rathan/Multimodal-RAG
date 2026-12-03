import { defineConfig } from "@playwright/test";

// Backend: real FastAPI app with fake external services (backend/scripts/e2e_server.py).
// Browser: Microsoft Edge by default because the bundled Chromium cannot decode H.264 video, which the
// in-browser duration check needs. Override with E2E_CHANNEL (e.g. "chrome") or E2E_CHANNEL="" for Chromium.
const channel = process.env.E2E_CHANNEL ?? "msedge";

export default defineConfig({
  testDir: "tests/e2e",
  testMatch: /.*\.spec\.ts/,
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: "http://localhost:5180", channel: channel || undefined, trace: "retain-on-failure" },
  globalSetup: "./tests/e2e/global-setup.ts",
  webServer: [
    {
      command: ".venv\\Scripts\\python.exe scripts\\e2e_server.py",
      cwd: "../backend",
      url: "http://localhost:8010/api/health",
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "npx vite --port 5180 --strictPort",
      url: "http://localhost:5180",
      env: { VITE_API_BASE_URL: "http://localhost:8010" },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});

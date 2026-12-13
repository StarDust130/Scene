import { defineConfig } from '@playwright/test';

const liveBookings = process.env.SCENE_BOOKING_E2E === '1';
const baseURL = liveBookings ? 'http://localhost:5194' : 'http://localhost:5173';

export default defineConfig({
  testDir: './e2e',
  testMatch: liveBookings ? '**/bookings-live.spec.ts' : '**/*.spec.ts',
  testIgnore: liveBookings ? [] : '**/bookings-live.spec.ts',
  use: { baseURL, browserName: 'chromium' },
  webServer: liveBookings ? [
    {
      command: 'uv run python tests/booking_browser_server.py',
      cwd: '../api',
      url: 'http://127.0.0.1:8194/api/health/ready',
      gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 },
    },
    {
      command: 'npm run dev -- --host localhost --port 5194 --bypass-lock',
      env: { VITE_API_BASE_URL: 'http://127.0.0.1:8194' },
      url: baseURL,
    },
  ] : {
    command: 'npm run dev -- --host localhost',
    url: baseURL,
    reuseExistingServer: !process.env.CI,
  },
});

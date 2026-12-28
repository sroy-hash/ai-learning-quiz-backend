import { defineConfig, devices } from '@playwright/test';

// The steps build on each other's data; the name survives a worker restart after a failed step.
process.env.JOURNEY_RUN ??= Date.now().toString(36);

/** The full journey against the real API. Use scripts/run_journey.sh, which starts everything it needs. */
export default defineConfig({
  testDir: './tests-live',
  workers: 1,
  forbidOnly: !!process.env.CI,
  reporter: [['list']],
  outputDir: process.env.PLAYWRIGHT_OUTPUT ?? 'test-results/live',
  expect: { timeout: 10_000 },
  use: {
    ...devices['Desktop Chrome'],
    baseURL: process.env.WEB_URL ?? 'http://127.0.0.1:5199',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
});

import { defineConfig, devices } from '@playwright/test';

// The steps build on each other's data; the name survives a worker restart after a failed step.
process.env.JOURNEY_RUN ??= Date.now().toString(36);

/** The full journey against the real API. Use scripts/run_journey.sh, which starts everything it needs. */
export default defineConfig({
  testDir: './tests-live',
  // The files do not share data, so they run side by side. A real AI on a laptop answers one question at a time: 1.
  workers: Number(process.env.JOURNEY_WORKERS ?? 2),
  forbidOnly: !!process.env.CI,
  reporter: [['list']],
  outputDir: process.env.PLAYWRIGHT_OUTPUT ?? 'test-results/live',
  expect: { timeout: 10_000 },
  use: {
    ...devices['Desktop Chrome'],
    baseURL: process.env.WEB_URL ?? 'http://127.0.0.1:5199',
    actionTimeout: 30_000,
    // JOURNEY_ARGS=--headed JOURNEY_SLOW=400 shows the browser at a speed people can follow.
    launchOptions: { slowMo: Number(process.env.JOURNEY_SLOW ?? 0) },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
});

import { defineConfig, devices } from '@playwright/test';

// Resolve env. Local dev: source ~/.e2e-creds before running. CI: set as
// GitHub Actions secrets and inject via env. Claude Code on Web: set in
// the cloud environment's Variables panel.
const required = ['E2E_TEST_EMAIL', 'E2E_TEST_PASSWORD', 'E2E_BASE_URL', 'E2E_API_URL'];
for (const k of required) {
  if (!process.env[k]) throw new Error(`Missing env var ${k}. See tests/e2e/README.md.`);
}

export default defineConfig({
  testDir: '.',
  testMatch: /.*\.spec\.mjs$/,
  // Serial — these tests share an account on prod, parallelism would race.
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  timeout: 240_000,
  expect: { timeout: 30_000 },
  use: {
    baseURL: process.env.E2E_BASE_URL,
    ignoreHTTPSErrors: true,
    viewport: { width: 1440, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
});

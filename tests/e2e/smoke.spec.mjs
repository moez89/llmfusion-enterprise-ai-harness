// Smoke: login → send a fixed prompt → assert final answer rendered, no
// console errors. ~60-90s on prod. This is the single end-to-end test that
// burns LLM tokens on each run; everything else (regression, visual) reuses
// the conversation it leaves behind.

import { test, expect } from '@playwright/test';
import { login, ensureSmokeCouncil, selectCouncilInSidebar, waitForStage3, SMOKE_COUNCIL_NAME } from './lib/auth.mjs';

test('login + send + Stage 3 renders', async ({ page, context }) => {
  const errors = [];
  page.on('pageerror', e => errors.push(`pageerror: ${e.message}`));
  page.on('console', m => {
    if (m.type() !== 'error') return;
    const t = m.text();
    // Pre-login probes always 401 before the auth cookie lands; not a real
    // error. We watch only post-login errors.
    if (t.includes('401')) return;
    errors.push(`console: ${t.slice(0, 200)}`);
  });

  await login(page);
  await ensureSmokeCouncil(context.request);
  await page.reload({ waitUntil: 'networkidle' });
  await selectCouncilInSidebar(page);

  await page.locator('textarea').fill('What is the capital of France? Answer in one word.');
  await page.locator('button:has-text("Send")').first().click();

  await waitForStage3(page);

  // Sanity: the actual answer should mention Paris.
  await expect(page.getByText(/Paris/i).first()).toBeVisible();

  // No uncaught errors during the run.
  expect(errors, errors.join('\n')).toHaveLength(0);
});

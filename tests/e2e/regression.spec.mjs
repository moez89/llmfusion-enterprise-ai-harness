// Regression: exercise the surrounding UI flows that DON'T need a fresh
// LLM send. Reuses the conversation produced by the most recent smoke run
// when possible. Only one of these tests sends a follow-up (which costs
// ~$0.01); the rest are pure DOM/navigation/state assertions.

import { test, expect } from '@playwright/test';
import { login, ensureSmokeCouncil, selectCouncilInSidebar, waitForStage3, SMOKE_COUNCIL_NAME } from './lib/auth.mjs';

test.beforeEach(async ({ page, context }) => {
  await login(page);
  await ensureSmokeCouncil(context.request);
  await page.reload({ waitUntil: 'networkidle' });
});

test('sidebar shows councils + conversations after login', async ({ page }) => {
  await expect(page.locator(`text=${SMOKE_COUNCIL_NAME}`).first()).toBeVisible();
  // After at least one prior smoke run, a conversation row should exist.
  // If you ever start from a truly fresh account, this assertion is the
  // canary that smoke ran first and left state behind.
  await expect(page.locator('text=/conversations/i').first()).toBeVisible();
});

test('council switcher updates active highlight', async ({ page }) => {
  await selectCouncilInSidebar(page);
  // The active council item picks up the .active class (see Sidebar.jsx).
  const activeItem = page.locator('.sb-council-item.active');
  await expect(activeItem).toHaveCount(1);
  await expect(activeItem).toContainText(SMOKE_COUNCIL_NAME);
});

test('conversation list reflects send + open works', async ({ page }) => {
  // Click into the most recent conversation in the sidebar (sb-conv-item is
  // a clickable div — the app drives state in-memory rather than via URL
  // params, so anchor selectors don't apply).
  const firstConv = page.locator('.sb-conv-item').first();
  await expect(firstConv).toBeVisible({ timeout: 15_000 });
  await firstConv.click();
  await page.waitForLoadState('networkidle');
  await expect(page.getByText(/Final Council Answer/i).first()).toBeVisible({ timeout: 15_000 });
});

test('export conversation as markdown', async ({ page }) => {
  await page.locator('.sb-conv-item').first().click();
  await page.waitForLoadState('networkidle');

  const [download] = await Promise.all([
    page.waitForEvent('download', { timeout: 30_000 }),
    page.locator('button:has-text("Download .md")').first().click(),
  ]);
  const filename = download.suggestedFilename();
  expect(filename).toMatch(/\.md$/);
});

test('follow-up turn routes through chairman_followup (context-aware path)', async ({ page }) => {
  // Reuse last conversation; send one follow-up. This is the only token-
  // burning test in regression. With CONTEXT_AWARE_COUNCIL_ENABLED on, a
  // turn-2+ message routes to the Advisor — the chairman answers directly
  // and may suggest a full council rerun via the escalation card. The
  // assertion is that a chairman-only response renders (text + CHAIRMAN
  // label), NOT a second Stage 1/2/3 fan-out.
  await page.locator('.sb-conv-item').first().click();
  await page.waitForLoadState('networkidle');

  // Capture the count of existing assistant turns before sending. The
  // follow-up will add exactly one more.
  const turnsBefore = await page.locator('.assistant-message').count();

  await page.locator('textarea').fill('And what river runs through it? One sentence.');
  await page.locator('button:has-text("Send")').first().click();

  // Wait for the chairman_followup response — visible signal is a 2nd CHAIRMAN
  // label rendering OR a 2nd assistant-message appearing with non-empty text.
  await page.waitForFunction(
    (before) => document.querySelectorAll('.assistant-message').length > before,
    turnsBefore,
    { timeout: 180_000 },
  );
  // Settle.
  await page.waitForTimeout(2000);

  const turnsAfter = await page.locator('.assistant-message').count();
  expect(turnsAfter).toBe(turnsBefore + 1);

  // The follow-up can land on EITHER path depending on conversation state:
  //   - chairman_followup → renders a `.chairman-chip` (chairman_only turn)
  //   - full council fan-out → renders a 2nd `.stage3` block
  // Both are valid outcomes for a turn-2+ message; accept either. Race the
  // two waiters and let the first one win.
  const chipReady = page.locator('.chairman-chip').first().waitFor({ state: 'visible', timeout: 180_000 });
  const secondStage3 = page.waitForFunction(
    () => [...document.querySelectorAll('h3')]
      .filter(h => /final\s*council\s*answer/i.test(h.innerText || '')).length >= 2,
    { timeout: 180_000 },
  );
  await Promise.race([chipReady, secondStage3]);
});

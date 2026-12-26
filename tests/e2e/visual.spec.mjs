// Visual baselines for key public + post-login screens. Zero LLM sends —
// these only render pages and screenshot. Run with `--update-snapshots` to
// re-baseline after intentional UI changes.

import { test, expect } from '@playwright/test';
import { login, ensureSmokeCouncil, SMOKE_COUNCIL_NAME } from './lib/auth.mjs';

// Helper — mask elements that change per-render so the diff is meaningful.
// Add new selectors here as we hit churn (credit balance, dates, free-credit
// banner, conversation titles, etc.).
const VOLATILE = [
  '.sb-credit-balance, [class*="credit" i]',
  '[class*="date" i], time',
  // Conversation titles grow with each test run on a shared prod account;
  // exact-pixel match across the sidebar list is hopeless without masking.
  '.sb-conv-item',
  // Optional banner Account/2FA setup nag, conditionally rendered.
  '[class*="banner" i], [role="alert"]',
];

const mask = (page) => VOLATILE.map(sel => page.locator(sel));

// For the chat-with-answer page, the entire message stream area is dynamic
// (varying prompts/responses/timestamps). Mask the whole assistant message
// block — what we're actually verifying with the visual baseline is that
// the page chrome (sidebar shape, top bar, composer, layout) hasn't drifted.
const CHAT_DYNAMIC = [
  '.messages-container, [class*="messages" i]',
];

test('login page', async ({ page }) => {
  await page.goto('/login', { waitUntil: 'networkidle' });
  await expect(page).toHaveScreenshot('login.png', { mask: mask(page), maxDiffPixelRatio: 0.02 });
});

test('chat page with sidebar, post-login (empty conversation state)', async ({ page, context }) => {
  await login(page);
  await ensureSmokeCouncil(context.request);
  await page.reload({ waitUntil: 'networkidle' });
  await expect(page).toHaveScreenshot('chat-empty.png', { mask: mask(page), maxDiffPixelRatio: 0.02 });
});

test('chat page showing an existing council run (Stage 1 + 2 + 3)', async ({ page }) => {
  await login(page);
  // Wait for the sidebar's conversation list to populate; an unconditional
  // .first() check races against the GET /api/conversations response.
  const firstConv = page.locator('.sb-conv-item').first();
  await firstConv.waitFor({ state: 'visible', timeout: 15_000 }).catch(() => {});
  if (await firstConv.count() === 0) {
    test.skip(true, 'No conversations yet — run smoke first.');
  }
  await firstConv.click();
  await page.waitForLoadState('networkidle');
  await expect(page.getByText(/Final Council Answer/i).first()).toBeVisible({ timeout: 15_000 });
  // Mask both the volatile sidebar items AND the full message stream area
  // — content varies per run, only the page chrome should be diff-able.
  const allMasks = [...mask(page), ...CHAT_DYNAMIC.map(sel => page.locator(sel))];
  await expect(page).toHaveScreenshot('chat-with-answer.png', { mask: allMasks, maxDiffPixelRatio: 0.02 });
});

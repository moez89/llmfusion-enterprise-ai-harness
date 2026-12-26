// Streaming UX quality: verify interactive behaviour *during* SSE generation.
//
// Unlike smoke (wait-for-final-answer) these tests assert on scroll position,
// user interaction, and DOM state while tokens are still arriving. Each test
// that sends a message costs ~$0.01-$0.02 (same cheap council as smoke).
//
// Coverage:
//   1. Scroll freedom — user can scroll up during Stage 1 without being
//      yanked back to the bottom on every token.
//   2. Auto-scroll resume — returning to the bottom re-engages auto-scroll.
//   3. New-message scroll — sending a message always scrolls to bottom.
//   4. Stage transitions — scroll position is preserved across stage boundaries.
//   5. Stage 1 streaming indicators — blinking cursor, live tab roster, and
//      CouncilProgress all render while tokens arrive.
//   6. Mobile viewport — all scroll assertions repeated at 390×844.

import { test, expect } from '@playwright/test';
import {
  login,
  ensureSmokeCouncil,
  selectCouncilInSidebar,
  waitForStage3,
  SMOKE_COUNCIL_NAME,
} from './lib/auth.mjs';

// ─── Helpers ───────────────────────────────────────────────────────────────

/** Wait until at least one Stage 1 streaming token has rendered. */
async function waitForStage1Streaming(page, timeout = 120_000) {
  await page.waitForSelector('.streaming-text', { state: 'visible', timeout });
}

/** Wait for the Stage 1 "(live)" header — signals streaming has started. */
async function waitForStage1Live(page, timeout = 120_000) {
  await page.waitForFunction(
    () => {
      const headers = [...document.querySelectorAll('.stage-title')];
      return headers.some(h => /individual responses.*live/i.test(h.innerText || ''));
    },
    { timeout },
  );
}

/** Read scroll metrics from the messages container. */
function getScrollMetrics(page) {
  return page.evaluate(() => {
    const el = document.querySelector('.messages-container');
    if (!el) return null;
    return {
      scrollTop: el.scrollTop,
      scrollHeight: el.scrollHeight,
      clientHeight: el.clientHeight,
      distanceFromBottom: el.scrollHeight - el.scrollTop - el.clientHeight,
    };
  });
}

/** Scroll the messages container to a specific pixel offset from the top. */
function scrollContainerTo(page, top) {
  return page.evaluate((t) => {
    const el = document.querySelector('.messages-container');
    if (el) el.scrollTop = t;
  }, top);
}

/** Scroll the messages container to the very top. */
function scrollToTop(page) {
  return scrollContainerTo(page, 0);
}

/** Scroll the messages container to the very bottom. */
function scrollToBottom(page) {
  return page.evaluate(() => {
    const el = document.querySelector('.messages-container');
    if (el) el.scrollTop = el.scrollHeight;
  });
}

/**
 * Send a prompt and wait for Stage 1 streaming to begin.
 * Returns once at least one model's tokens are visible.
 */
async function sendAndWaitForStreaming(page, prompt) {
  await page.locator('textarea').fill(prompt);
  await page.locator('button:has-text("Send")').first().click();
  await waitForStage1Streaming(page);
}

// ─── Shared setup ──────────────────────────────────────────────────────────

// All tests in this file share a single login + council bootstrap.
test.beforeEach(async ({ page, context }) => {
  await login(page);
  await ensureSmokeCouncil(context.request);
  await page.reload({ waitUntil: 'networkidle' });
  await selectCouncilInSidebar(page);
});

// ─── Desktop viewport (1440×900, inherited from playwright.config) ─────────

test.describe('Desktop — streaming UX during generation', () => {

  test('user can scroll up during Stage 1 without being forced back down', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'Explain the water cycle in detail. Include evaporation, condensation, precipitation, and collection.',
    );

    // Scroll to the very top of the messages container.
    await scrollToTop(page);
    // Small pause to let any rogue auto-scroll fire.
    await page.waitForTimeout(1500);

    const after = await getScrollMetrics(page);
    // The user should still be near the top — NOT forced back to the bottom.
    // Allow a small tolerance (50px) for any layout shifts.
    expect(after.scrollTop, 'scroll position should remain near top').toBeLessThan(50);

    // Wait for the run to finish so we don't leave a dangling stream.
    await waitForStage3(page);
  });

  test('auto-scroll resumes when user scrolls back to bottom', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'List the planets in the solar system with one fact about each.',
    );

    // Scroll up to disengage auto-scroll.
    await scrollToTop(page);
    await page.waitForTimeout(500);
    const midway = await getScrollMetrics(page);
    expect(midway.scrollTop).toBeLessThan(50);

    // Now scroll back to the bottom to re-engage.
    await scrollToBottom(page);
    await page.waitForTimeout(500);

    // Capture scroll height, then wait for more tokens to arrive and push
    // the content taller.
    const baseline = await getScrollMetrics(page);
    await page.waitForTimeout(2000);
    const updated = await getScrollMetrics(page);

    // If auto-scroll re-engaged, the container should have followed the
    // growing content — distanceFromBottom stays small even as scrollHeight
    // increased.
    if (updated.scrollHeight > baseline.scrollHeight) {
      expect(
        updated.distanceFromBottom,
        'should auto-scroll after returning to bottom',
      ).toBeLessThan(150);
    }

    await waitForStage3(page);
  });

  test('sending a new message always scrolls to bottom', async ({ page }) => {
    // First, generate a full conversation so the container has scrollable content.
    await sendAndWaitForStreaming(page, 'What is 2+2? One word.');
    await waitForStage3(page);

    // Scroll to the top — simulating a user reading earlier content.
    await scrollToTop(page);
    await page.waitForTimeout(300);
    const before = await getScrollMetrics(page);
    expect(before.scrollTop).toBeLessThan(50);

    // Send a second message — should scroll to the bottom.
    await page.locator('textarea').fill('Now what is 3+3? One word.');
    await page.locator('button:has-text("Send")').first().click();

    // Wait for the assistant placeholder / loading indicator to appear.
    await page.waitForSelector('.loading-indicator, .streaming-text, .council-progress', {
      state: 'visible',
      timeout: 30_000,
    });
    await page.waitForTimeout(500);

    const after = await getScrollMetrics(page);
    expect(
      after.distanceFromBottom,
      'sending a message should scroll to bottom',
    ).toBeLessThan(150);

    await waitForStage3(page);
  });

  test('scroll position preserved across stage transitions (Stage 1 → 2 → 3)', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'Name three primary colors. One sentence each.',
    );

    // Scroll up partway — not all the way to top, just away from bottom.
    await scrollContainerTo(page, 100);
    await page.waitForTimeout(500);
    const duringS1 = await getScrollMetrics(page);

    // Wait for Stage 2 to start (peer rankings).
    await page.waitForFunction(
      () => {
        const headers = [...document.querySelectorAll('.stage-title, .council-progress-label')];
        return headers.some(h => /stage 2|peer rank/i.test(h.innerText || ''));
      },
      { timeout: 180_000 },
    );
    await page.waitForTimeout(500);
    const duringS2 = await getScrollMetrics(page);

    // The user scrolled to ~100px; the system should NOT have jumped them
    // far from that position. Allow generous tolerance because new DOM
    // elements (Stage 2 card) may shift layout slightly, but the scroll
    // should not snap to the absolute bottom.
    expect(
      duringS2.distanceFromBottom,
      'should not jump to bottom on stage transition when user scrolled up',
    ).toBeGreaterThan(50);

    await waitForStage3(page);
  });

  test('Stage 1 streaming shows live indicators (cursor, tabs, progress)', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'Compare Python and JavaScript in three sentences.',
    );

    // 1. Blinking cursor should be visible.
    await expect(
      page.locator('.streaming-cursor').first(),
    ).toBeVisible();

    // 2. The "(live)" label should be in the Stage 1 header.
    const stage1Header = page.locator('.stage-title').filter({ hasText: /live/i }).first();
    await expect(stage1Header).toBeVisible();

    // 3. At least one tab button should be rendered for a responding model.
    const tabs = page.locator('.stage1 .tab');
    await expect(tabs.first()).toBeVisible();
    const tabCount = await tabs.count();
    expect(tabCount, 'at least one model tab during streaming').toBeGreaterThanOrEqual(1);

    // 4. CouncilProgress should show a "responded" counter.
    const progress = page.locator('.council-progress');
    if (await progress.count() > 0) {
      await expect(progress.locator('.council-progress-count').first()).toBeVisible();
    }

    // 5. Clicking a different tab should switch displayed content.
    if (tabCount >= 2) {
      const secondTab = tabs.nth(1);
      await secondTab.click();
      await expect(secondTab).toHaveClass(/active/);
    }

    await waitForStage3(page);
  });

  test('textarea is disabled during generation', async ({ page }) => {
    await page.locator('textarea').fill('What color is the sky? One word.');
    await page.locator('button:has-text("Send")').first().click();

    // Wait for the loading state to kick in.
    await page.waitForSelector('.loading-indicator, .streaming-text, .council-progress', {
      state: 'visible',
      timeout: 30_000,
    });

    // The send button or textarea should be disabled while a run is active.
    const sendBtn = page.locator('button:has-text("Send")').first();
    const textarea = page.locator('textarea').first();
    const btnDisabled = await sendBtn.isDisabled().catch(() => false);
    const taDisabled = await textarea.isDisabled().catch(() => false);
    expect(
      btnDisabled || taDisabled,
      'either send button or textarea should be disabled during generation',
    ).toBe(true);

    await waitForStage3(page);
  });

});

// ─── Mobile viewport (iPhone 14 Pro — 390×844) ────────────────────────────

test.describe('Mobile — streaming UX during generation', () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test('user can scroll up during Stage 1 on mobile without being yanked back', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'What is photosynthesis? Explain briefly.',
    );

    await scrollToTop(page);
    await page.waitForTimeout(1500);

    const after = await getScrollMetrics(page);
    expect(after.scrollTop, 'mobile: scroll should stay near top').toBeLessThan(50);

    await waitForStage3(page);
  });

  test('auto-scroll re-engages after scrolling back to bottom on mobile', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'Describe the Eiffel Tower in three sentences.',
    );

    // Disengage by scrolling up.
    await scrollToTop(page);
    await page.waitForTimeout(500);

    // Re-engage by scrolling to bottom.
    await scrollToBottom(page);
    await page.waitForTimeout(500);

    const baseline = await getScrollMetrics(page);
    await page.waitForTimeout(2000);
    const updated = await getScrollMetrics(page);

    if (updated.scrollHeight > baseline.scrollHeight) {
      expect(
        updated.distanceFromBottom,
        'mobile: should auto-scroll after returning to bottom',
      ).toBeLessThan(150);
    }

    await waitForStage3(page);
  });

  test('touch-scroll up preserves position across stage transitions on mobile', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'Name five fruits. One word each.',
    );

    // Simulate scroll-up via programmatic scroll (touch events are abstracted).
    await scrollContainerTo(page, 80);
    await page.waitForTimeout(500);

    // Wait for Stage 2.
    await page.waitForFunction(
      () => {
        const headers = [...document.querySelectorAll('.stage-title, .council-progress-label')];
        return headers.some(h => /stage 2|peer rank/i.test(h.innerText || ''));
      },
      { timeout: 180_000 },
    );
    await page.waitForTimeout(500);

    const metrics = await getScrollMetrics(page);
    expect(
      metrics.distanceFromBottom,
      'mobile: should not snap to bottom on stage transition',
    ).toBeGreaterThan(30);

    await waitForStage3(page);
  });

  test('streaming cursor and model tabs render correctly on mobile viewport', async ({ page }) => {
    await sendAndWaitForStreaming(
      page,
      'What is gravity? One sentence.',
    );

    // Cursor visible.
    await expect(page.locator('.streaming-cursor').first()).toBeVisible();

    // At least one tab.
    const tabs = page.locator('.stage1 .tab');
    await expect(tabs.first()).toBeVisible();

    // Tabs should not overflow past the viewport width.
    const tabsBox = await page.locator('.stage1 .tabs').first().boundingBox();
    if (tabsBox) {
      expect(
        tabsBox.width,
        'tabs container should fit within mobile viewport',
      ).toBeLessThanOrEqual(390);
    }

    await waitForStage3(page);
  });

});

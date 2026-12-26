// Shared helpers — login, council bootstrap.

const SMOKE_COUNCIL_NAME = 'E2E Smoke Council';
// Four cheap members + a distinct chairman keeps each test send under ~$0.02
// and avoids the OpenAI-direct rate-limit lane entirely. Adjust models here
// if these slugs ever rotate out of the council/chairman registries.
const SMOKE_COUNCIL_MEMBERS = [
  'qwen/qwen3.6-plus',
  'z-ai/glm-5.1',
  'google/gemini-2.5-flash',
  'moonshotai/kimi-k2.5',
];
const SMOKE_COUNCIL_CHAIRMAN = 'google/gemini-2.5-pro';

export async function login(page) {
  await page.goto(process.env.E2E_BASE_URL + '/app', { waitUntil: 'networkidle' });
  await page.locator('input[type=email]').fill(process.env.E2E_TEST_EMAIL);
  await page.locator('input[type=password]').fill(process.env.E2E_TEST_PASSWORD);
  await Promise.all([
    page.waitForURL(/\/app\/chat/),
    page.locator('button[type=submit]').click(),
  ]);
  await page.waitForLoadState('networkidle');
}

export async function ensureSmokeCouncil(request) {
  const list = await request.get(process.env.E2E_API_URL + '/api/councils').then(r => r.json());
  const councils = Array.isArray(list) ? list : (list.councils || []);
  const existing = councils.find(c => c.name === SMOKE_COUNCIL_NAME);
  if (existing) return existing;
  const created = await request.post(process.env.E2E_API_URL + '/api/councils', {
    data: {
      name: SMOKE_COUNCIL_NAME,
      description: 'Auto-managed by tests/e2e/. Safe to delete; will be re-created.',
      member_models: SMOKE_COUNCIL_MEMBERS,
      chairman_model: SMOKE_COUNCIL_CHAIRMAN,
    },
  });
  if (!created.ok()) {
    throw new Error(`Failed to create smoke council: ${created.status()} ${await created.text()}`);
  }
  return created.json();
}

export async function selectCouncilInSidebar(page, councilName = SMOKE_COUNCIL_NAME) {
  await page.locator(`text=${councilName}`).first().click();
  await page.waitForLoadState('networkidle');
}

// Wait for the chairman to finish synthesizing — the "Stage 3: Final Council
// Answer" header is the user-visible signal that the run is done. Timeout
// generous because real councils on prod can take 60-120s depending on slow
// members.
export async function waitForStage3(page, opts = {}) {
  const { timeout = 180_000 } = opts;
  await page.waitForFunction(
    () => {
      const headers = [...document.querySelectorAll('h3, [class*="header" i]')];
      return headers.some(h => /final\s*council\s*answer/i.test(h.innerText || ''));
    },
    { timeout },
  );
}

export { SMOKE_COUNCIL_NAME };

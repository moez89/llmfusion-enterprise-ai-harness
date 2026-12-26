# tests/e2e — End-to-end Playwright tests

Three flavors, all driven by headless Chromium:

- **`smoke.spec.mjs`** — login → fire one council send → assert final answer
  renders + no console errors. ~60–90s. Single LLM-burning test.
- **`regression.spec.mjs`** — sidebar/council/conversation flows + markdown
  export + one follow-up turn. Reuses smoke's conversation. ~3–5 min total.
- **`visual.spec.mjs`** — pixel-diff baselines for login, empty chat, and
  chat-with-existing-answer. Zero LLM sends. Re-baseline with
  `npm run test:visual:update` after intentional UI changes.

## Required env vars

Set in **Claude Code on Web environment variables** (cloud sessions),
GitHub Actions secrets (CI), or a local `~/.e2e-creds` file you `source`
before running:

```
E2E_TEST_EMAIL=...           # test account email
E2E_TEST_PASSWORD=...        # test account password
E2E_BASE_URL=https://llmfusion.app   # frontend
E2E_API_URL=https://console.llmfusion.app  # backend (subdomain — same cookie scope)
```

The test account is durable — once provisioned, the suite is idempotent:
the smoke council is created on first run and reused thereafter.

## Run

```bash
cd tests/e2e
npm install
npx playwright install chromium   # one-time

npm run test:smoke        # ~60-90s
npm run test:regression   # ~3-5 min
npm run test:visual       # ~30s (assumes baselines exist)

npm test                  # all three sequentially
```

## Cost guardrails

- Smoke fires **1 LLM send** per run (4 cheap council members + 1 chairman).
- Regression fires **1 follow-up send** per run.
- Visual fires **0 LLM sends** — pure rendering.

Total per full run: ~**$0.02–0.04** of LLM credit on prod. Account has
$5 trial credit by default.

## Why a single account / sequential runs

The suite shares a single prod account, so parallel runs would race on
conversation state. `workers: 1, fullyParallel: false` in `playwright.config.mjs`
enforces serialization.

## Updating visual baselines

When UI changes are intentional (new layout, recolor, etc.) re-baseline:

```bash
npm run test:visual:update
git add baselines/*.png
git commit -m "tests/e2e: refresh visual baselines after <change>"
```

Then push and let CI pick up the new baselines.

## CI integration (next step)

A GitHub Actions workflow that runs `npm test` on every PR against
`master` is the natural follow-up. It needs `E2E_TEST_EMAIL` /
`E2E_TEST_PASSWORD` set as repo secrets. Add it under
`.github/workflows/e2e.yml` when ready — until then run locally before
shipping UI-touching PRs.

# The Self-Documenting Repo — Documentation Standard v1.1

> **How to use this file (for the human):**
> 1. **New repo:** give this whole file to your AI agent with the instruction: *"Scaffold this repository per §2 of the attached standard, with real stub content for THIS project, and adopt §7 as your standing documentation contract."*
> 2. **Existing repo:** commit this file as `docs/DOCUMENTATION-STANDARD.md`, paste §7 into the repo's `CLAUDE.md` / `AGENTS.md`, and add the files from §4–§6 (`PULL_REQUEST_TEMPLATE.md`, `docs-guard.yml`, `ui-registry-check.mjs`, its workflow). Then tell the agent: *"Backfill the documentation tree and UI registry to match the current codebase."*
> 3. **Every task after that:** the contract in §7 is self-sustaining — the agent reads the memory before working and writes to it in every PR; CI blocks drift.

> **How to use this file (for the AI agent):** This document is a binding standard, not a suggestion. §7 is your operating contract. When scaffolding, never create empty placeholder files — every file gets real content about this specific project.

---

## §1 — Six laws that keep docs alive

Documentation systems don't fail from missing files; they fail from missing update mechanisms. The laws are the mechanism; the files in §2 are where the output lands.

1. **The PR is the unit of documentation.** Docs change in the same pull request as the behavior they describe — never in a follow-up "update docs" task. Commits stay small and mechanical; the PR carries the narrative and the doc updates.
2. **One fact, one home.** Every fact lives in exactly one file; every other file links to it. Duplication is where rot starts, because one copy always gets updated and the other doesn't.
3. **"Why" is append-only.** Decisions are recorded as numbered ADRs and never edited or deleted. When a decision changes, a new record supersedes the old one and links back. This is what makes the project's entire lifecycle readable years later — including the roads not taken.
4. **Every doc has a named update trigger.** A doc without a "touch this when X" condition will silently rot. §3 assigns one trigger per file; the PR template in §6 replays those triggers as a checklist.
5. **Docs say why; code says how.** Never document what a reader can get from the code itself. Document intent, constraints, decisions, trade-offs, and the map — the things a `git clone` cannot reveal.
6. **The repo is the wiki.** No Confluence, Notion, or GitHub-Wiki satellite for engineering docs. In-repo Markdown versions with the code, shows up in diffs and PR review, renders on GitHub, and is visible to every AI agent that clones the repo.

---

## §2 — The repo layout

Scaffold this on day one — with real stub content, never empty files. An empty file teaches the team (and the agent) that the file doesn't matter.

```
your-repo/
├── README.md                      ← front door: what, why, quickstart, index of all docs
├── CHANGELOG.md                   ← human-readable history (Keep a Changelog format)
├── CONTRIBUTING.md                ← dev setup, test commands, branch & PR rules
├── CLAUDE.md / AGENTS.md          ← agent operating manual + the doc contract (§7)
├── LICENSE
├── .github/
│   ├── PULL_REQUEST_TEMPLATE.md   ← doc-impact checklist (§6)
│   └── workflows/                 ← docs-guard.yml (§6) + ui-registry-check.yml (§5)
├── docs/
│   ├── product.md                 ← problem, users, current bets, explicit non-goals
│   ├── architecture.md            ← context, components, data flow, invariants (Mermaid)
│   ├── structure.md               ← annotated directory map: where things live & go
│   ├── ui/registry/<route>.yaml   ← every button, icon, input — keyed by data-testid (§5)
│   ├── ui/components.md           ← design-system catalog: each component documented once
│   ├── project-plan.md            ← phases, dependencies, status, completion log
│   ├── deployment.md              ← environments, deploy & rollback, config reference
│   ├── runbook.md                 ← known failures, alerts, recovery procedures
│   ├── data-model.md              ← entities, relationships, migration policy
│   ├── glossary.md                ← domain terms, one meaning each
│   └── decisions/                 ← ADRs: the append-only memory (§4)
│       ├── 0001-record-decisions.md
│       └── NNNN-<slug>.md
├── scripts/ui-registry-check.mjs  ← drift guard: code testids ↔ registry (§5)
└── src/…                          ← plus a README.md inside any non-obvious module
```

**Small project?** Collapse, don't delete: merge `runbook.md` into `deployment.md` and `data-model.md` into `architecture.md`. Keep `decisions/`, `project-plan.md`, the UI registry, and the PR template even for tiny repos — they're the memory, and they cost almost nothing.

---

## §3 — Every file, its job, its trigger

Each file gets one job and one update trigger. The trigger is the anti-rot device — it's what the PR checklist asks about.

### The front door

| File | Job | Update when |
|---|---|---|
| `README.md` | What this is, who it's for, current status, a quickstart that works in under 5 minutes, and a linked index of every doc. The wiki's home page. | Quickstart commands change, top-level behavior changes, or a new doc is added. |
| `CHANGELOG.md` | Human-readable release history in Keep-a-Changelog format (Added / Changed / Fixed / Removed under `[Unreleased]`, stamped at release). | Every PR that changes behavior adds one line. Append-only. |
| `CONTRIBUTING.md` | Environment setup, how to run tests, branch naming, commit convention, PR process. | Tooling, test commands, or process changes. |
| `CLAUDE.md` / `AGENTS.md` | The AI agent's operating manual: build/test commands, conventions, gotchas, and the documentation contract (§7). | A convention changes or an agent repeats a mistake worth preventing. |

### The wiki — docs/

| File | Job | Update when |
|---|---|---|
| `docs/product.md` | Product intent: the problem, who has it, current bets, explicit non-goals. Makes pivoting an informed act instead of a restart. | Strategy, audience, or scope shifts (record the shift as an ADR too). |
| `docs/architecture.md` | System context, major components and responsibilities, data flow, invariants. Mermaid diagrams (text-based, diff in PRs, render on GitHub). Links to shaping ADRs. **System altitude only — element detail lives in the UI registry (§5).** | A component, boundary, dependency, or flow is added, removed, or rewired. |
| `docs/structure.md` | Annotated directory tree: what lives where and where new things should go. Complex modules also get a short README next to the code. | Directories are added, moved, or repurposed. |
| `docs/project-plan.md` | Phases with scope, status (done / current / next / later), dependencies between them. Completed phases move to a dated append-only log. | A PR advances or completes a phase, or priorities reorder. |
| `docs/deployment.md` | Environments table, how a change reaches production, rollback, and a config/env-var reference (names and purpose — **never values or secrets**). | Infra, environments, env vars, or the deploy path changes. |
| `docs/runbook.md` | Known failure modes, what alerts mean, step-by-step recovery, escalation. Written for 3am: numbered steps, no prose. | An incident happens or a new failure mode is discovered. Every incident pays a doc tax. |
| `docs/data-model.md` | Entities, relationships, migration policy. Point to the schema source of truth rather than duplicating column lists. | Entities or relationships change; schema detail stays generated/linked. |
| `docs/glossary.md` | Domain terms with exactly one meaning each. | A new domain term enters the code or a term's meaning shifts. |

### The element layer — docs/ui/

| File | Job | Update when |
|---|---|---|
| `docs/ui/components.md` | Design-system catalog: each component (Button, IconButton, Input…) documented once — variants, sizes, tokens, states, usage rules, test file. Registry entries reference these instead of restating them. | A component or variant is added, changed, or retired. |
| `docs/ui/registry/<route>.yaml` | One structured file per route listing **every interactive element**, keyed by its `data-testid`: source file:line, component + variant, icon, handler, API calls, state it reads, design tokens, a11y, analytics, tests covering it. YAML, not prose — agents query it, CI validates it. | Any interactive element is added, changed, or removed — same PR, enforced by `ui-registry-check`. |

### The memory — docs/decisions/

| File | Job | Update when |
|---|---|---|
| `docs/decisions/NNNN-slug.md` | Architecture Decision Records: one file per significant decision — context, options considered, decision, consequences. Numbered, dated, append-only. Reading newest-to-oldest reconstructs the project's entire reasoning history. | **Never** — write a new ADR that supersedes the old one and cross-link both. |

**When does a change deserve an ADR?** Adding or replacing a dependency, framework, or external service; choosing between two viable architectures; changing the data model, API shape, or deployment topology; reversing an earlier decision; anything expensive to undo. Rule of thumb: if two reasonable engineers could have chosen differently, record why you chose this.

---

## §4 — Templates

Copy these as-is. Deliberately short — a template anyone can fill in three minutes gets filled; a thorough one gets skipped.

### `docs/decisions/NNNN-slug.md` (ADR)

```markdown
# NNNN. Short decision title in the imperative

Date: YYYY-MM-DD
Status: Accepted            <!-- Proposed | Accepted | Superseded by NNNN -->
Supersedes: —               <!-- link the ADR this replaces, if any -->

## Context
What situation forced a decision? Constraints, deadlines, and the
problem in 3–5 sentences. Written so a reader in two years gets it.

## Options considered
1. Option A — one line on why it was plausible
2. Option B — one line on why it was plausible

## Decision
We will <the choice>, because <the decisive reasons>.

## Consequences
What becomes easier, what becomes harder, what we're betting on,
and what would make us revisit this (link the future ADR here when
that happens).
```

### `docs/project-plan.md`

```markdown
# Project plan

Last updated: YYYY-MM-DD (update in the PR that changes status)

## Phases

| # | Phase              | Scope (one line)                  | Depends on | Status  |
|---|--------------------|-----------------------------------|-----------|---------|
| 1 | Foundation         | Auth, data model, CI/CD           | —         | Done    |
| 2 | Core workflow      | The one job users hire us for     | 1         | Current |
| 3 | Billing            | Plans, payments, invoicing        | 2         | Next    |
| 4 | Integrations       | Zapier + public API               | 2         | Later   |

## Current phase — detail
Tasks, owners, and open questions for the phase marked Current only.
(Detail for future phases lives in issues, not here.)

## Completion log (append-only)
- YYYY-MM-DD — Phase 1 done (PR #12). Notes: what shipped, what was
  descoped and why, links to relevant ADRs.

## Descoped / rejected
Things we decided NOT to do, with a link to the ADR that says why —
so they don't get re-proposed from scratch every quarter.
```

### `docs/architecture.md`

```markdown
# Architecture

## Context
What this system is, who uses it, and the 3–4 external systems it
talks to. One Mermaid context diagram:

​```mermaid
flowchart LR
  U[User] --> W[Web app]
  W --> A[API]
  A --> D[(Database)]
  A --> S[3rd-party service]
​```

## Components
| Component | Responsibility (one line)      | Code lives in |
|-----------|--------------------------------|---------------|
| Web app   | …                              | apps/web      |
| API       | …                              | apps/api      |

## Key flows
The 2–3 flows that explain 80% of the system (e.g. signup, the core
job, billing) — a short Mermaid sequence diagram each.

## Invariants
Rules that must always hold ("all writes go through the API",
"tenant data never crosses org boundaries"). A PR that breaks one
of these needs an ADR, not just a review.

## Shaped by
- [ADR-0003 — Choose Postgres over Mongo](decisions/0003-….md)
- [ADR-0007 — Queue-based ingestion](decisions/0007-….md)
```

### `README.md`

```markdown
# Project name

One paragraph: what this is, who it's for, and its current status
(prototype / beta / production).

## Quickstart
​```bash
git clone … && cd …
cp .env.example .env   # see docs/deployment.md for variable meanings
npm install && npm run dev
​```
Must work in under 5 minutes. If a command here changes, this file
changes in the same PR.

## Documentation map
| Doc | Read it for |
|-----|-------------|
| [Product](docs/product.md) | The problem, users, bets, non-goals |
| [Architecture](docs/architecture.md) | Components, flows, invariants |
| [Structure](docs/structure.md) | Where code lives & where new code goes |
| [UI registry](docs/ui/registry/) | Every interactive element, per route |
| [UI components](docs/ui/components.md) | Design-system catalog |
| [Project plan](docs/project-plan.md) | Phases, status, what's next |
| [Deployment](docs/deployment.md) | Environments, deploy, rollback |
| [Runbook](docs/runbook.md) | When something is on fire |
| [Data model](docs/data-model.md) | Entities & relationships |
| [Decisions](docs/decisions/) | Why things are the way they are |
| [Glossary](docs/glossary.md) | What our words mean |
| [Contributing](CONTRIBUTING.md) | How to develop & submit PRs |
```

---

## §5 — The UI registry: every element tracked

AI agents can maintain a level of detail no human team ever could — every button, icon, and input mapped to its source, dependencies, design, and tests. The catch: hand-written detail rots fastest of all. So this layer is **structured data validated by CI against the code — never prose**.

- **The join key.** Every interactive element carries a stable `data-testid`, written as a static string literal in the code. That one id is what the registry entry, the tests, and the analytics event all key on — one identifier, three places, and the CI check below keeps them honest. For repeated list items, put the id on the template element and document it once.
- **One file per route.** Shard the registry by page. Diffs stay small and reviewable, and an agent about to change the checkout page loads `checkout.yaml` — not a 4,000-line inventory of the whole app.
- **Altitude still applies.** `architecture.md` stays the system map; `docs/ui/components.md` documents each design-system component once; a registry entry records the *instance* and references the component. Two kinds of fields coexist in an entry: **code facts** (`source`, `handler`, `calls`) that must match the code exactly and are machine-checkable, and **intent facts** (`disabled-when`, `notes`) that record what *should* happen — the part only a doc can say.

### `docs/ui/registry/checkout.yaml` (schema by example)

```yaml
# One file per route/page. Every interactive element gets an entry.
route: /checkout
page: Checkout
source: apps/web/src/pages/checkout.tsx
flow: docs/architecture.md#key-flows (Checkout)

elements:
  - id: checkout-pay-button            # = data-testid in code (the join key)
    type: button
    label: "Pay now"
    component: Button                  # documented once in docs/ui/components.md
    variant: primary / lg
    icon: lock                         # icon name + set (lucide)
    source: apps/web/src/pages/checkout.tsx:142
    handler: submitPayment()           # the function the click reaches
    calls:
      - POST /api/payments             # endpoints this element triggers
    reads-state: [cart.total, user.payment-method]
    states: [default, hover, focus, loading, disabled]
    disabled-when: cart is empty, or a payment is already in flight
    design:
      tokens: [color.primary, radius.md, space.3]
      figma: node 1042:317             # design source of truth, if you use one
    a11y: aria-label "Pay now"; reachable by Tab; Enter activates
    analytics: checkout_pay_clicked
    tests:
      - e2e/checkout.spec.ts :: "pays with saved card"
      - e2e/checkout.spec.ts :: "stays disabled while cart is empty"
    critical: true                     # critical elements must list an e2e test
    notes: >
      Double-click is debounced client-side; the server also rejects
      duplicate idempotency keys (ADR-0009).

  - id: checkout-edit-address-icon
    type: icon-button
    label: none (icon-only)
    component: IconButton
    icon: pencil
    source: apps/web/src/components/AddressCard.tsx:58
    handler: openAddressModal()
    calls: []
    reads-state: [user.addresses]
    states: [default, hover, focus]
    design:
      tokens: [color.muted, size.icon.sm]
    a11y: aria-label "Edit address" (required — icon-only control)
    analytics: address_edit_opened
    tests:
      - e2e/checkout.spec.ts :: "edits shipping address"
    critical: false
    notes: Rendered once per address card; id sits on the template element.
```

### `docs/ui/components.md`

```markdown
# UI component catalog

One entry per design-system component. Registry entries reference
these instead of restating variants and tokens.

## Button
- Source: packages/ui/src/Button.tsx
- Variants: primary | secondary | ghost | destructive · sizes sm | md | lg
- Tokens: color.primary, color.surface, radius.md, space.2–4
- States: default, hover, focus-visible, loading (spinner replaces
  label, width locked), disabled
- Rules: one primary button per view; destructive variant requires a
  confirm step (ADR-0011)
- Tests: packages/ui/src/Button.test.tsx

## IconButton
- Source: packages/ui/src/IconButton.tsx
- Variants: sm | md · ghost only
- Rules: aria-label is REQUIRED — icon-only controls have no text.
  Icons come from lucide-react only; no ad-hoc SVGs (ADR-0006).
- Tests: packages/ui/src/IconButton.test.tsx
```

### `scripts/ui-registry-check.mjs` (drift guard, no dependencies)

```js
// Fails CI when code and registry disagree.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const SRC_DIRS = ["src", "apps", "packages"];   // adjust to your layout
const REG_DIR  = "docs/ui/registry";

const walk = (d) => readdirSync(d).flatMap((f) => {
  const p = join(d, f);
  return statSync(p).isDirectory() ? walk(p) : [p];
});

const codeFiles = SRC_DIRS.flatMap((d) => { try { return walk(d); } catch { return []; } })
  .filter((p) => /\.(tsx?|jsx?|vue|svelte|html)$/.test(p));
const codeIds = new Set(codeFiles.flatMap((p) =>
  [...readFileSync(p, "utf8").matchAll(/data-testid=["']([\w:-]+)["']/g)].map((m) => m[1])));

const regFiles = walk(REG_DIR).filter((p) => /\.ya?ml$/.test(p));
const regIds = new Set(regFiles.flatMap((p) =>
  [...readFileSync(p, "utf8").matchAll(/^\s*-\s*id:\s*([\w:-]+)/gm)].map((m) => m[1])));

const undocumented = [...codeIds].filter((id) => !regIds.has(id));
const stale        = [...regIds].filter((id) => !codeIds.has(id));

if (undocumented.length)
  console.error("In code but missing from docs/ui/registry:\n  " + undocumented.join("\n  "));
if (stale.length)
  console.error("In registry but gone from code:\n  " + stale.join("\n  "));
if (undocumented.length + stale.length) process.exit(1);
console.log(`ui-registry-check: ${codeIds.size} elements in code, all documented. In sync.`);
```

### `.github/workflows/ui-registry-check.yml`

```yaml
name: ui-registry-check
on: pull_request
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - run: node scripts/ui-registry-check.mjs
```

**The change workflow this enables:** "make the pay button confirm before charging" → the agent opens `checkout.yaml`, reads the entry — source line, handler, API call, current states, the two tests that cover it — makes the minute change, updates `states` and `notes`, and extends exactly those tests. Nothing rediscovered, nothing missed. Worthwhile extension once stable: make CI also require that every `critical: true` entry lists at least one e2e test.

---

## §6 — Enforcement: PR template & CI

The PR template makes doc impact an explicit question on every change; CI makes silence impossible. Note the design: "no docs affected" is a legitimate answer — but it must be claimed in writing, never defaulted into.

### `.github/PULL_REQUEST_TEMPLATE.md`

```markdown
## What & why
<!-- 1–3 sentences. Link the issue and the phase in docs/project-plan.md. -->

## Changes
-

## Documentation impact — required, check every line that applies
- [ ] `CHANGELOG.md` — entry added under [Unreleased]
- [ ] `docs/project-plan.md` — phase/task status updated
- [ ] `docs/architecture.md` — components, boundaries, or flows changed
- [ ] `docs/ui/registry/` — element entries added/updated/removed for
      any button, icon, input, or menu item this PR touches
- [ ] `docs/decisions/` — new ADR NNNN added (new dependency, pattern,
      data-model/API/deploy change, or reversal of an earlier decision)
- [ ] `docs/deployment.md` — env vars, infra, or deploy steps changed
- [ ] `README.md` — quickstart or top-level behavior changed
- [ ] `CLAUDE.md` / `AGENTS.md` — conventions or commands changed
- [ ] `docs/glossary.md` — new or changed domain term
- [ ] **No docs affected** because: ___________________________
      <!-- must be filled in if nothing above is checked -->

## Verification
<!-- How you tested. Paste command output, not adjectives. -->
```

### `.github/workflows/docs-guard.yml`

```yaml
name: docs-guard
on: pull_request

jobs:
  docs-updated:
    runs-on: ubuntu-latest
    # Escape hatch: maintainers apply the 'docs-not-needed' label
    # for pure refactors — a visible, reviewable exemption.
    if: ${{ !contains(github.event.pull_request.labels.*.name, 'docs-not-needed') }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Require doc updates alongside code changes
        run: |
          git fetch origin ${{ github.base_ref }}
          CHANGED=$(git diff --name-only origin/${{ github.base_ref }}...HEAD)
          echo "$CHANGED"
          # Only enforce when real code changed:
          echo "$CHANGED" | grep -qE '^(src|app|apps|lib|api|infra)/' || exit 0
          # Pass if any doc was touched in the same PR:
          echo "$CHANGED" | grep -qE '(^docs/|(^|/)README\.md$|^CHANGELOG\.md$|^CLAUDE\.md$|^AGENTS\.md$)' && exit 0
          echo "::error::Code changed but no documentation was touched. Update docs in this PR, or have a maintainer apply the 'docs-not-needed' label."
          exit 1
```

### Conventions that make the history itself readable

**Conventional Commits** (`feat:`, `fix:`, `docs:`, `refactor:` with a scope) make `git log` scannable and let tools draft the changelog. **Squash-merge with the PR number in the title** means every commit on `main` is one reviewed change that links back to its full discussion — the PR description becomes a permanent, searchable document, so write it like one. Add a **CODEOWNERS** entry for `docs/decisions/` so decision records always get a deliberate review, and a scheduled **link checker** (e.g. lychee) so dead links surface instead of silently accumulating.

---

## §7 — The agent contract (paste into CLAUDE.md / AGENTS.md)

```markdown
## Documentation contract (non-negotiable)

### On creating a new repo
Scaffold the full documentation tree (README, CHANGELOG, CONTRIBUTING,
CLAUDE.md, .github/PULL_REQUEST_TEMPLATE.md, .github/workflows/docs-guard.yml,
docs/{product,architecture,structure,project-plan,deployment,runbook,
data-model,glossary}.md, docs/ui/components.md, docs/ui/registry/,
docs/decisions/, scripts/ui-registry-check.mjs and its workflow)
with real stub content describing THIS project — never empty
placeholder files. ADR 0001 records the decision to keep docs in-repo
using this structure.

### Before starting any task (read the memory)
1. Read README.md, docs/product.md, and docs/project-plan.md (current phase).
2. Skim docs/decisions/ newest-first until the relevant context is clear.
3. For UI work, read docs/ui/registry/<route>.yaml for the pages you
   will touch, and docs/ui/components.md for the components involved.
4. Never propose something an accepted ADR already rejected without
   explicitly addressing that ADR — supersede it, don't ignore it.

### On every PR (write to the memory)
Docs ship in the SAME PR as the change they describe — never "later",
never in a separate docs PR. Complete the PR template's documentation
checklist truthfully; if no doc is affected, say why in the
"No docs affected because" line.
- CHANGELOG.md: add an entry under [Unreleased] for any behavior change.
- docs/project-plan.md: update the status of the phase/task this advances;
  on completing a phase, append to the completion log with the PR number.
- docs/architecture.md: update if components, boundaries, dependencies,
  or flows changed; keep Mermaid diagrams in sync.
- docs/ui/registry/<route>.yaml: entries for any interactive element
  this PR adds, changes, or removes (see UI registry rules below).
- docs/deployment.md: update if env vars, infra, or deploy steps changed
  (names and purpose only — never secret values).
- README.md: update if quickstart commands or top-level behavior changed.
- docs/glossary.md: add any new domain term you introduced.

### When to write an ADR (docs/decisions/NNNN-slug.md)
Write one whenever you: add or replace a dependency, framework, or
service; choose between two or more viable approaches; change the data
model, API shape, or deployment topology; or reverse an earlier
decision. New ADR gets the next number and, if it replaces one, marks
the old ADR "Superseded by NNNN" — that status line is the ONLY
permitted edit to an existing ADR.

### UI element registry (docs/ui/) — element-level tracking
- Every interactive element (button, icon-button, acting link, input,
  menu item) gets a stable data-testid, written as a static string
  literal. That id is the join key between code, registry, and tests.
  For repeated list items, put the id on the template element and
  document it once.
- ADD an element  = data-testid in code + a complete registry entry
  in docs/ui/registry/<route>.yaml + at least one test selecting that
  id — all in the same PR.
- CHANGE an element (label, handler, variant, icon, API call, state
  logic) = update its registry entry and its tests in the same PR.
- REMOVE an element = delete its entry (git keeps the history) and
  remove or update its tests.
- Renaming a data-testid is a breaking change to the registry and the
  test suite: update all three places, or do not rename.
- Fill every field of the schema. Code facts (source:line, handler,
  calls) must match the code exactly; intent fields (disabled-when,
  notes) must state what SHOULD happen, including edge cases.
- Run `node scripts/ui-registry-check.mjs` before pushing; CI fails
  the PR on any drift between code testids and registry ids.

### Standing rules
- One fact, one home: state each fact in one file and link to it
  everywhere else. Never copy-paste content between docs.
- Append-only history: never rewrite or delete ADRs, changelog entries,
  or plan-log entries.
- Docs say why; code says how. Don't narrate code in prose; record
  intent, constraints, and decisions.
- Prefer generated reference docs (OpenAPI, schema dumps) over
  handwritten copies of the same information.
- Prefer Mermaid over image files for diagrams; prefer text over
  screenshots of anything that changes.
- Detail belongs at its altitude: element facts in docs/ui/registry,
  component rules in docs/ui/components.md, system shape in
  docs/architecture.md. Each layer links down; none restates another.
- Be exhaustive, not brief: these files are written and read by
  agents, so complete entries beat summaries. Rot is prevented by
  the CI checks, not by writing less.
```

---

## §8 — Anti-patterns

Each of these feels productive in the moment and quietly kills the system.

- ✕ **The follow-up docs PR.** "I'll document it after merge" is how drift starts. → Docs in the same PR, enforced by docs-guard.
- ✕ **One giant DOCUMENTATION.md.** Merge-conflict magnet nobody reads or owns. → One file per concern, each with its own update trigger.
- ✕ **Docs that narrate the code.** Function-by-function prose rots on the next refactor and buries the docs that matter. → Document intent, constraints, and decisions only.
- ✕ **Editing history to match the present.** Rewriting old ADRs or changelog entries destroys the memory this system exists to keep. → Supersede with a new record.
- ✕ **The GitHub Wiki tab / external wiki.** A separate store that doesn't ship with clones, doesn't appear in PR diffs, and is invisible to agents. → Everything in `docs/`, in the repo.
- ✕ **Prose element inventories.** A hand-written table of buttons in architecture.md can't be validated — fiction within a week. → Structured YAML keyed by data-testid, CI-diffed against the code (§5).
- ✕ **Screenshots of things that change.** They rot silently and can't be diffed. → Text and Mermaid; screenshots only for frozen artifacts.
- ✕ **Checklists with no honest exit.** If every box must be checked, boxes get checked falsely. → Keep the "No docs affected because ___" line — an explicit, reviewable claim.
- ✕ **Scaffolding empty files.** An empty architecture.md teaches everyone the file is decoration. → Stub every file with real project-specific content on day one.

> ⚠️ **Secrets never belong in docs.** `deployment.md` lists variable *names and purposes*; values live in a secret manager.

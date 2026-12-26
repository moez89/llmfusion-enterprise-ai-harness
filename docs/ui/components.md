# UI component catalog

> One entry per reusable component. Registry entries in
> [`registry/`](registry/) reference these instead of restating props/behavior.
>
> **Note on this codebase:** there is no shared `Button`/`Input` design-system
> package — controls are native `<button>` / `<input>` / `<select>` elements
> styled by per-feature CSS classes and light-mode tokens (primary blue
> `#4a90e2`; markdown wrapped in `.markdown-content`). This catalog therefore
> documents (a) the **control conventions** and (b) the **reusable structural
> components**. Adopting a real `Button` component is a candidate future ADR.

## Control conventions (no shared component yet)

- **Button** — native `<button className="…">`; primary actions use the blue
  accent, destructive actions confirm first. One primary action per view.
- **Icon button** — `<button>` wrapping an inline SVG; **must** carry an
  `aria-label` (icon-only). Sidebar/topbar icons follow this.
- **Input / textarea / select** — native elements; the chat/Fusion composers use
  a 3-row textarea, Enter-to-send / Shift+Enter for newline.
- Every interactive element carries a `data-testid` (ADR-0002).

## Structural components

### Sidebar — `frontend/src/components/Sidebar.jsx`
App-shell navigation (councils list, account nav, admin nav gated by `isAdmin`,
credit balance, user footer). Registered in `registry/_app-shell.yaml`.

### DashboardTopbar — `frontend/src/App.jsx`
Top bar for `/app/*`: hamburger (mobile), route title (crumbs map), contextual
action. Registered in `registry/_app-shell.yaml`.

### ChatInterface — `frontend/src/components/ChatInterface.jsx`
The council chat surface: message list, composer, council selector, reasoning/
effort toggles, image attach.

### CouncilSelector / CouncilProgress — `components/CouncilSelector.jsx`, `CouncilProgress.jsx`
Pick the active council; show per-member "thinking/done/failed" status during a run.

### Stage1 / Stage2 / Stage3 — `components/Stage{1,2,3}.jsx`
The three deliberation renderers: per-model responses (tabs), raw peer evaluations
+ extracted rankings + aggregate, and the chairman's synthesized answer.

### ChairmanClarification / ChairmanFollowup — `components/Chairman*.jsx`
Context-aware council cards: clarifying-question prompt, and the chairman-only
follow-up answer with the council-rerun escalation affordance.

### MarketingChrome — `frontend/src/components/MarketingChrome.jsx`
Header/nav/footer for public marketing pages. Registered in `registry/_marketing-chrome.yaml`.

### support/ — SupportButton, SupportPanel, SupportMessage
Floating support launcher + chat panel (`components/support/`).

### auth/ — AuthLayout, OAuthButtons · settings/ — ApiKeyManager, MfaSettings, PasswordSettings · billing/ — CreditPurchase, UsageHistory · council/ — CouncilCard, ModelPicker
Feature-scoped composites; interactive elements inside them are registered on the
route that mounts them (or in `_app-shell` when app-wide).

### ConsentBanner, MfaBanner, NotificationOptIn, BrandMark, ErrorBoundary
Cross-cutting chrome (cookie consent, MFA nudge, push opt-in, logo, render guard).
`BrandMark` and `ErrorBoundary` render no interactive elements.

## Rules

- `aria-label` is REQUIRED on every icon-only control.
- Wrap rendered markdown in `.markdown-content`.
- Adding/changing an interactive element = update its `registry/` entry + tests
  in the same PR; run `node scripts/ui-registry-check.mjs` before pushing.

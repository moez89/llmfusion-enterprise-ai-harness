# Benchmark results

## Front-end — Lighthouse (executed)

**Run on:** 2026-06-04 · Lighthouse 12.8.2 · Chrome for Testing 149 (headless) ·
production `vite build` served via `vite preview` on `127.0.0.1:4173`.

Audited the public routes that load the same React SPA bundle the dashboard/chat
use. Two presets: **desktop** (minimal throttling) and **mobile** (Lighthouse
default: simulated slow-4G + 4× CPU throttle — the harsher, more realistic case).

> Note: localhost has ~0 network latency (TTFB ≈ 10 ms), so absolute load times
> are optimistic vs. a real deployment over the wire. CLS/TBT and bundle weight
> are deployment-independent and the meaningful signals here.

### Desktop preset

| Metric | Target | `/` (landing) | `/login` (SPA shell) |
|--------|--------|---------------|----------------------|
| Performance score | ≥ 90 | **100** | **100** |
| FCP | — | 0.5 s | 0.5 s |
| LCP | < 2.5s | 0.6 s | 0.6 s |
| TBT (INP proxy) | < 200ms | 0 ms | 0 ms |
| CLS | < 0.1 | 0 | 0 |
| Speed Index | — | 0.5 s | 0.5 s |

### Mobile preset (slow-4G + 4× CPU throttle)

| Metric | Target | `/` (landing) | `/login` (SPA shell) |
|--------|--------|---------------|----------------------|
| Performance score | ≥ 90 | **92** | **92** |
| FCP | — | 2.6 s | 2.6 s |
| LCP | < 2.5s | 2.7 s ⚠️ | 2.7 s ⚠️ |
| TBT (INP proxy) | < 200ms | 10 ms | 10 ms |
| CLS | < 0.1 | 0 | 0 |
| Speed Index | — | 2.6 s | 2.6 s |

**Page weight:** 283 KiB total / ~250 KiB JS over 9 requests.

**Takeaways**
- Performance is healthy: 100 desktop, 92 mobile (both ≥ 90 target).
- **TBT 0–10 ms** and **CLS 0** mean the main thread is idle and layout is
  stable — so the streaming UX (token rendering, per-member status animations)
  has ample headroom and won't jank. This is the metric most relevant to the
  recent work.
- ⚠️ **LCP 2.7 s on throttled mobile** is the only metric slightly over the
  2.5 s ideal. It's the initial bundle parse/paint, not a regression from the
  streaming work. If we want to shave it: code-split the marketing pages from the
  app shell, or preload the hero/font. Low priority given the ≥90 score.

Reports (HTML/JSON) are written to `bench/reports/` (git-ignored; reproducible
via `./lighthouse.sh`).

## Backend / SSE — k6 (not run here)

**Status: pending a live stack.** Unlike Lighthouse (which only needs a static
bundle + headless Chrome, both installable in this container), the k6 SSE test
needs a running backend + Postgres **and a funded OpenRouter key** — each
iteration triggers a real, paid council run. That can't be stood up in this
ephemeral container, so these numbers must come from staging/CI.

Run: `cd bench && BASE_URL=… EMAIL=… PASSWORD=… k6 run load_test.js`

| Metric | Target | Baseline (before) | After |
|--------|--------|-------------------|-------|
| ttfb_ms p95 (→ first SSE event) | < 1s app overhead | | |
| first_model_ms p95 (→ first visible answer) | OpenRouter-bound* | | |
| complete_ms p95 (→ full answer) | OpenRouter-bound* | | |
| stream_errors | < 1% | | |
| 5xx count | 0 | | |

\* Total time is dominated by model latency. The number we *moved* with this
change is **first_model_ms** (we now emit each council member the instant it
replies via `query_models_as_completed`, instead of waiting for the slowest), and
we eliminated **lost runs / blank pages** on disconnect (background task + DB
persistence + SSE heartbeats + auto-reconnect).

## Qualitative checks (manual, see PR description)

- [ ] Close the tab mid-run, reopen → answer resumes and completes.
- [ ] Per-member chips animate queued → thinking → received independently.
- [ ] Backgrounded tab fires the "answer ready" notification (when opted in).
- [ ] Network throttled mid-run → "reconnecting", never a blank page; heartbeats
      keep the SSE alive past idle-proxy limits.

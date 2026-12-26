# Product

> Intent, audience, bets, and non-goals. Strategy shifts are recorded as ADRs in
> [`docs/decisions/`](decisions/); the long-form narrative lives in
> [`PROJECT_MEMORY.md`](../PROJECT_MEMORY.md).

## Problem

A single LLM answers with confidence even when it is wrong, and users can't see
where models disagree. Model "routers" pick one model per query and hide the
disagreement entirely.

## What LLM Fusion is

A **multi-model deliberation** product. Several LLMs answer a question, then
**anonymously peer-review and rank each other's answers** (so no model plays
favorites), and a chairman model synthesizes a final answer with the
disagreement made visible. Every stage is inspectable.

Two surfaces sit on the same platform:

- **Council chat** (consumer) — the 3-stage deliberation, councils users can
  build, code review, benchmarks. Lives at `llmfusion.app`.
- **LLM Fusion** (enterprise) — an anonymization gateway that tokenizes PII
  before any model sees it (fail-closed anonymize → provider → de-anonymize,
  HMAC-token vault, hash-chained audit, per-org keys). See
  [`docs/architecture.md`](architecture.md) and the `planning/` studies.

## Who it's for

- Individuals and teams who want a higher-confidence answer than a single model
  gives, with the reasoning shown.
- Enterprises (initially UAE / GCC) that cannot send raw PII to model providers
  and need an auditable anonymization boundary — the Fusion use case.

## Current bets

- Anonymized peer review meaningfully reduces single-model bias and error.
- Enterprises will pay for a provider-agnostic PII boundary with an audit trail.
- A rebrand to **llmfusion.app** leads with the enterprise Fusion value — see
  [`DOMAIN_MIGRATION.md`](../DOMAIN_MIGRATION.md).

## Explicit non-goals

- Not a single-model chatbot or a model *router* (we surface disagreement, not
  hide it — see `frontend/src/pages/VsRoutersPage.jsx`).
- Not a data-labeling or fine-tuning platform.
- Fusion is not a general DLP suite — it is a PII-anonymization gateway in front
  of chat/completions.

## Status

Production (`llmfusion.app`). Fusion gateway + NER sidecar are live on the
Cloudflare-native stack (Workers + Durable Objects + LibreChat Container).

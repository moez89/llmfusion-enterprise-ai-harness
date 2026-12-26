# Architecture

> System altitude only. Element-level UI detail lives in the
> [UI registry](ui/registry/); component rules in [components](ui/components.md);
> deep operational detail in [`DEPLOYMENT.md`](../DEPLOYMENT.md). This file is
> the map that links down to them.

## Context

LLM Fusion is a web app whose backend fans a question out to several LLM
providers, runs a 3-stage deliberation, and (for enterprise Fusion traffic)
anonymizes PII before any provider sees it.

```mermaid
flowchart LR
  U[User / Browser] --> W[LibreChat Container<br/>Cloudflare]
  W --> API[Worker /v1<br/>routing + anonymize]
  API --> DO[(OrgStore / Vault / AuditChain DOs)]
  API --> NER[NER sidecar<br/>GLiNER · Railway]
  API --> OR[OpenRouter + direct providers]
```

The **Cloudflare Worker** (`deploy/fusion/cloudflare/src/`) is the live
OpenAI-compatible `/v1` surface (Option B routing). Fail-closed NER
anonymize → FusionVault HMAC tokens → provider → de-anonymize, plus
hash-chained AuditChain rows, runs on every chat path (routed, direct,
council). The Python `gateway/` remains the conformance-authoritative
implementation and the Railway fallback.

## Components

| Component | Responsibility (one line) | Code lives in |
|-----------|---------------------------|---------------|
| Frontend SPA | Council chat, Fusion chat, admin dashboards, marketing pages | `frontend/src` |
| Backend API | Auth, billing, council deliberation, conversations, Fusion proxies | `backend` |
| Council engine | 3-stage collect → anonymized rank → chairman synthesis | `backend/council.py` |
| Provider client | Parallel/streaming calls to OpenRouter + direct providers | `backend/openrouter.py`, `backend/config.py` |
| Fusion Worker | Live `/v1` chat: routing, fail-closed NER, vault, audit | `deploy/fusion/cloudflare/src` |
| Fusion gateway | Python OpenAI-compatible `/v1` (conformance authority) | `gateway/` |
| NER sidecar | GLiNER NER (EN+AR names/addresses/orgs) for the gateway | `ner_service/` |
| Fusion proxies | Session-gated `/api/fusion/*` + `/api/fusion/admin/*` | `backend/routers/fusion_proxy.py`, `fusion_admin_proxy.py` |

## Key flows

**Council deliberation** (the core job):

```mermaid
sequenceDiagram
  participant U as User
  participant A as Backend
  participant M as Council models
  participant C as Chairman
  U->>A: question
  A->>M: Stage 1 — collect answers (parallel)
  A->>M: Stage 2 — anonymized peer ranking (A/B/C…)
  A->>C: Stage 3 — synthesize final answer + rankings
  A-->>U: SSE stream (stage1/2/3 tokens + metadata)
```

**Fusion anonymized chat (Worker, live):** LibreChat → Worker
`POST /v1/chat/completions` → fail-closed NER + FusionVault tokenize →
provider (routed / OpenRouter / council) → de-anonymize SSE/JSON →
AuditChain inbound+outbound rows. 503 `anonymizer_down` if the sidecar
cannot run; raw PII never forwards.

**Fusion anonymized chat (Python gateway, conformance):** browser JWT → `/api/fusion/chat` (`get_current_user`)
→ backend swaps in `FUSION_GATEWAY_KEY` → in-process gateway `/v1/chat/completions`
→ anonymize (regex + NER sidecar) → provider → de-anonymize → SSE back.

## Invariants

- **Anonymized peer review:** Stage 2 models see `Response A/B/C…`, never model
  names; de-anonymization is client-side for display only.
- **Fail-closed anonymization:** if the Fusion anonymizer/NER cannot run, the
  request fails rather than sending raw PII to a provider.
- **Gateway key never reaches the browser:** Fusion pages send only the user's
  own JWT; the backend proxy applies `FUSION_GATEWAY_KEY` server-side.
- **Graceful auth failure:** a dead session (401 surviving a refresh) redirects
  to `/login` (global `lc:session-expired` event) — never a raw error surface.
- **Docs ship in the same PR** as the behavior they describe (see
  [`CLAUDE.md`](../CLAUDE.md) contract).

A PR that breaks an invariant needs an ADR, not just a review.

## Shaped by

- [ADR-0001 — Record architecture decisions in-repo](decisions/0001-record-architecture-decisions.md)
- [ADR-0002 — UI registry + docs-guard](decisions/0002-adopt-ui-registry-and-docs-guard.md)
- [ADR-0003 — Cloudflare-native in-region residency](decisions/0003-cloudflare-native-in-region-residency.md)
- `PROJECT_MEMORY.md` — Section 3 (architecture decisions) and the LLM Fusion era
- `planning/02-gateway-interface-spec.md` — Fusion gateway contract

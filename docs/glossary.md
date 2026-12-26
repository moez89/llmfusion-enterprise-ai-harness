# Glossary

> One meaning per term. Add a term when it enters the code or its meaning shifts.

| Term | Meaning |
|------|---------|
| **Council** | A named set of LLMs (members + a chairman) that deliberate on a question together. |
| **Chairman** | The model that synthesizes the final answer in Stage 3 from all responses + rankings. Can also act as an advisor for follow-ups ("Option C"). |
| **Stage 1 / 2 / 3** | Collect answers → anonymized peer ranking → chairman synthesis. |
| **Anonymized peer review** | Stage 2 shows models `Response A/B/C…`, never each other's identity, so they can't play favorites. De-anonymization is client-side, display-only. |
| **Aggregate ranking** | Average rank position of each answer across all peer evaluations. |
| **LLM Fusion** | The enterprise product: an anonymization gateway that tokenizes PII before any model sees it. |
| **Gateway** | The Fusion service (`gateway/`) exposing an OpenAI-compatible `/v1`, mounted in-process into the backend. |
| **Vault** | The store mapping a PII span to its deterministic HMAC token (and back), encrypted at rest. |
| **Audit chain** | The append-only, hash-chained log of Fusion anonymization events; a broken link means tampering. |
| **NER sidecar** | The GLiNER-based named-entity service (`ner_service/`) the gateway calls for names/addresses/orgs (EN+AR). |
| **`direct` spec** | The Fusion "model" that routes a chat straight through the gateway to `FUSION_DIRECT_MODEL`. |
| **Deployment key** | `FUSION_GATEWAY_KEY` — the operator bearer the backend applies server-side; never sent to the browser. |
| **Per-org key** | A gateway key issued per organization for enterprise tenants. |
| **`data-testid`** | The stable string id on every interactive element; the join key between code, the UI registry, and tests (ADR-0002). |
| **UI registry** | `docs/ui/registry/*.yaml` — one entry per interactive element, CI-validated against code testids. |
| **ADR** | Architecture Decision Record — one append-only file per significant decision in `docs/decisions/`. |
| **Fusion Admin** | The operator console (`/app/fusion-admin`) for audit chain, usage, vault, orgs; gated by `ADMIN_EMAILS`. |
| **Console (Org Admin Console)** | Self-serve org management UI at `web.llmfusion.app/console` — settings, team invites, model access. Not to be confused with `console.llmfusion.app`, the machine-facing API host. |
| **Council rerun / escalation** | When a chairman-only follow-up suggests re-running the full council on a rewritten question. |

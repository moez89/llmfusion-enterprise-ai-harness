# Data model

> Entities and relationships at the map level. The schema **source of truth** is
> the SQLAlchemy models / migrations in `backend/` (and the Fusion vault schema in
> `gateway/`) — point there rather than duplicating column lists here.

## Stores

- **Consumer DB** (`DATABASE_URL`, Postgres/Neon) — users, auth, councils,
  conversations, billing, usage.
- **Fusion DB** (`FUSION_DATABASE_URL`, separate Postgres) — the PII vault
  (HMAC-token ↔ ciphertext) and the hash-chained audit log. Deliberately isolated
  from the consumer DB.
- **Attachments** (Cloudflare R2) — uploaded files; extracted text is inlined into
  requests when R2 is unconfigured.

## Core entities (consumer)

```mermaid
erDiagram
  USER ||--o{ CONVERSATION : owns
  USER ||--o{ COUNCIL : owns
  USER ||--o{ OAUTH_ACCOUNT : links
  COUNCIL ||--o{ CONVERSATION : scopes
  CONVERSATION ||--o{ MESSAGE : contains
  MESSAGE ||--o{ MODEL_CALL_LOG : records
  USER ||--o{ SUPPORT_TICKET : files
```

- **User** — identity, plan, credit balance, `mfa_enabled`, admin via `ADMIN_EMAILS`.
  Credit clawbacks on Stripe `charge.refunded` write a negative
  `CreditTransaction` (`description="Credit refund"`) keyed by the original
  PaymentIntent so retries are idempotent.
- **Council** — a named set of member models + a chairman model. Built-in councils
  are read-only; users fork via duplicate (`PROJECT_MEMORY.md`).
- **Conversation → Message** — an assistant message holds `stage1/stage2/stage3`
  plus ephemeral metadata (label→model map, aggregate rankings — not persisted).
- **ModelCallLog** — per-model call telemetry (`cost_usd`, provider) powering the
  admin dashboard.

## Fusion entities

- **Vault token** — deterministic HMAC token ↔ encrypted PII span, per org/session.
- **Audit entry** — append-only, hash-chained (`prev_hash` → `hash`); a broken
  chain flags tampering. Concurrency guarded by `pg_advisory_xact_lock`
  (`PROJECT_MEMORY.md`, `planning/06`).

## Migration policy

Schema changes ship with their migration in the same PR. Never hand-edit a
lockfile or generated schema; regenerate with the repo's tooling. The Fusion DB
must stay a separate database/branch from the consumer DB.

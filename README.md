# LLM Fusion — Enterprise AI Harness

> **Created by [Moez Shabbir Rampurwala](https://github.com/moez89) · [LinkedIn](https://www.linkedin.com/in/moezshabbir/)**
> Copyright 2026 Moez Shabbir Rampurwala c/o [INS Sales and Solutions FZE-LLC](https://www.ins.ae)

The open-source core of [LLM Fusion](https://llmfusion.app), an enterprise AI gateway
with PII safeguards. A fusion of AI models for enterprises that need governance,
auditability, and privacy without giving up model choice.

## What this is

Most teams either run a raw model API (no governance) or a black-box router
(no auditability). LLM Fusion's harness sits in between and is fully auditable:

- **Multi-model council** — ask one question, get independent answers, anonymized
  peer review between models, and a chairman synthesis in the final response
  (3-stage deliberation, `backend/council.py`).
- **PII-safe gateway** — a governance gateway (`gateway/`) with named-entity
  redaction (`ner_service/`), request envelopes, audit logging, GCC-region
  validation and per-org isolation.
- **Leak-bench conformance suite** (`conformance/`) — a fixture-driven test harness
  that proves redaction works: PII, secrets, and key material across English and
  Arabic fixtures. No gateway claim ships without passing it.
- **Chat frontend** (`frontend/`) — React/Vite app for council sessions,
  folders, usage and auth flows.

## Provenance

The multi-model council concept and the earliest prototype descend from
[Andrej Karpathy's llm-council](https://github.com/karpathy/llm-council) project.
Everything that makes this an enterprise harness — the governance gateway, NER
redaction service, GCC validators, audit pipeline, conformance/leak-bench suite,
org isolation, auth, usage accounting and the hardened frontend — is original
work by the author above.

## Architecture at a glance

```
user → frontend (React) → gateway (policy, audit, NER) → providers (OpenRouter/direct)
                              │
                              ├─ ner_service  (PII detection + redaction)
                              ├─ council runner (3-stage: opinions → peer review → synthesis)
                              └─ conformance/ (leak-bench gates)
```

## Quickstart

```bash
# 1. Backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add at least one provider API key
python -m backend.main

# 2. Frontend
cd frontend && npm install && npm run dev
```

Or use the provided helpers: `start.sh` / `start.bat` (dev) and `install.bat` (one-time setup).

## Running the conformance suite

```bash
pytest conformance -q        # leak-bench: PII/secrets must never pass through
```

## Repository layout

| Path | Purpose |
|---|---|
| `backend/` | FastAPI council engine: stages, auth, usage, billing plumbing |
| `gateway/` | Enterprise gateway: policy, envelopes, audit, vault, GCC validators |
| `ner_service/` | Standalone PII detection/redaction service |
| `conformance/` | Leak-bench fixtures + tests that gate every release |
| `frontend/` | React + Vite chat UI |
| `docs/` | Architecture, data model, product docs, legal |
| `bench/` | Published benchmark results (leak-rate, load, lighthouse) |

## What is not in this repo

The managed cloud layer (hosted org console, Cloudflare edge routing,
and billing configuration) runs the same core you see here. Self-host the
harness with your own keys and providers, or use [llmfusion.app](https://llmfusion.app).

## License

Apache License 2.0 — see [LICENSE](LICENSE). Redistribution must preserve the
[NOTICE](NOTICE) file, which carries the author's attribution:

> Copyright 2026 Moez Shabbir Rampurwala c/o INS Sales and Solutions FZE-LLC (www.ins.ae)
> GitHub: [github.com/moez89](https://github.com/moez89) · LinkedIn: [/in/moezshabbir](https://www.linkedin.com/in/moezshabbir/)

## Security

Found a vulnerability? See [SECURITY.md](SECURITY.md). This codebase is built
deny-first: no un-redacted PII leaves the gateway boundary in any supported flow.

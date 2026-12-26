# Structure

> Where things live and where new things go. Update when directories are added,
> moved, or repurposed.

```
llm-fusion/
├── backend/                  ← FastAPI app (run as `python -m backend.main`, port 8001)
│   ├── main.py               ← app, CORS, router mounts, Fusion /v1 mount
│   ├── config.py             ← COUNCIL_MODELS, CHAIRMAN_MODEL, all env-var reads
│   ├── council.py            ← 3-stage deliberation core
│   ├── openrouter.py         ← provider client (parallel + streaming)
│   ├── auth.py               ← JWT, get_current_user, require_admin
│   ├── billing.py            ← Stripe checkout/portal/webhooks
│   ├── storage.py            ← conversation persistence
│   └── routers/              ← per-feature API routers (fusion_proxy, admin_dashboard, …)
├── gateway/                  ← LLM Fusion anonymization gateway (mounted into backend.main)
│   ├── main.py, pipeline.py  ← app + anonymize→provider→de-anonymize pipeline
│   ├── detector.py, ner.py   ← PII detection (regex + NER sidecar client)
│   ├── vault.py, audit.py    ← HMAC-token vault + hash-chained audit
│   └── routers/              ← chat, admin, models
├── ner_service/              ← GLiNER NER sidecar (own Railway service, port 8003)
├── frontend/                 ← React + Vite SPA (Vercel)
│   └── src/
│       ├── App.jsx           ← router + protected chat shell (DashboardTopbar)
│       ├── api.js            ← API client (auth headers, refresh, session-expired)
│       ├── contexts/         ← AuthContext
│       ├── pages/            ← one component per route (31 pages)
│       └── components/       ← shared UI (Sidebar, ChatInterface, Stage*, …)
├── conformance/              ← Fusion conformance test suite (pytest)
├── bench/                    ← leak_report.md (0-leak benchmark)
├── planning/                 ← Fusion design studies (findings, spec, risk register)
├── docs/                     ← this documentation tree (see README doc map)
│   ├── ui/registry/          ← per-route element registry (data-testid keyed)
│   └── decisions/            ← ADRs (append-only)
├── scripts/                  ← ui-registry-check.mjs + misc scripts
└── .github/workflows/        ← CI (pr-guard, docs-guard, ui-registry-check, tests, …)
```

## Where new things go

- **A new API endpoint** → a router in `backend/routers/`, mounted in `backend/main.py`.
- **A new frontend page** → `frontend/src/pages/`, a `<Route>` in `App.jsx`, a
  crumb in `DashboardTopbar`, a sidebar entry, and a `docs/ui/registry/<route>.yaml`.
- **A shared UI component** → `frontend/src/components/`, documented once in
  [`docs/ui/components.md`](ui/components.md).
- **A new env var** → read in `backend/config.py` (or `gateway/config.py`),
  documented by name/purpose in [`DEPLOYMENT.md`](../DEPLOYMENT.md) and `.env.example`.
- **A significant decision** → a new ADR in [`docs/decisions/`](decisions/).

Complex modules should carry a short `README.md` next to the code.

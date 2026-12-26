# Contributing

## Dev setup

**Backend** (FastAPI, port 8001 — run from the repo root):
```bash
cp .env.example .env          # see docs/deployment.md for variable meanings
uv sync                       # or: pip install -r requirements.txt
python -m backend.main        # NOT from inside backend/ (relative imports)
```

**Frontend** (React + Vite, port 5173):
```bash
cd frontend
npm install
npm run dev
```

`start.sh` runs both for local dev.

## Tests & checks

| What | Command |
|------|---------|
| Frontend unit tests | `cd frontend && npm test` (Vitest) |
| Frontend build | `cd frontend && npm run build` |
| Frontend lint | `cd frontend && npm run lint` |
| UI registry drift | `node scripts/ui-registry-check.mjs` |
| Fusion conformance | `uv run python -m pytest conformance/tests -q` |
| Backend/gateway tests | `uv run python -m pytest -q` |

Run the relevant checks locally before pushing — CI runs them too.

## Branches, commits, PRs

- **Branch** off `master`. Never push directly to `master`.
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `docs:`, `refactor:` with a scope) so `git log` stays scannable.
- **PRs** merge into `master` via **squash-merge** with the PR number in the title.
  Fill in `.github/PULL_REQUEST_TEMPLATE.md` — including the **documentation-impact
  checklist** (docs ship in the SAME PR) and the **Project-memory** entry.
- **PR Guard** requires the branch to contain the tip of `master` and every
  deleted file to be acknowledged in the PR body. **docs-guard** requires a doc
  touch when code changes (or a maintainer `docs-not-needed` label for pure refactors).

## The documentation contract

This repo is self-documenting: read `docs/product.md`, `docs/project-plan.md`, and
the newest ADRs before starting; update docs in the same PR as the change. The
full contract is in [`CLAUDE.md`](CLAUDE.md) and the standard in
[`docs/DOCUMENTATION-STANDARD.md`](docs/DOCUMENTATION-STANDARD.md).

"""B12-lite + enterprise-trial admin endpoints.

Audit chain status/export, vault stats, and per-org management (gateway key
rotate, BYOK set/clear, enable/disable). Protected by the deployment bearer
key — the operator credential for now; proper RBAC lands with A5 SSO.

Endpoints:
  GET    /v1/admin/audit/status
  GET    /v1/admin/audit/export
  GET    /v1/admin/vault/stats
  GET    /v1/admin/orgs
  POST   /v1/admin/orgs
  POST   /v1/admin/orgs/{org_id}/rotate
  PUT    /v1/admin/orgs/{org_id}/byok
  DELETE /v1/admin/orgs/{org_id}/byok
  POST   /v1/admin/orgs/{org_id}/enable
  POST   /v1/admin/orgs/{org_id}/disable
"""

from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select, text

from ..audit import default_log
from ..auth import require_gateway_key
from ..errors import GatewayError
from ..org_store import OrgRow, OrgStore
from ..persist import _ensure, persist_enabled, verify_chain_p

router = APIRouter(prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_gateway_key)])


# ---------------------------------------------------------------------------
# audit + vault
# ---------------------------------------------------------------------------


def _status_mem() -> dict:
    log = default_log()
    return {"store": "memory", "rows": len(log), "head": log.head, "valid": log.verify()}


async def _status_db() -> dict:
    vault = await _ensure()
    async with vault.engine.connect() as conn:
        row = (await conn.execute(text("SELECT COUNT(*), MAX(seq) FROM fusion_audit_log"))).one()
        last_hash = (
            await conn.execute(
                text("SELECT hash FROM fusion_audit_log ORDER BY seq DESC LIMIT 1")
            )
        ).scalar_one_or_none()
    count = int(row[0]) if row else 0
    # Full offline-style recompute of the chain (tamper proof, not just head).
    check = await verify_chain_p()
    return {
        "store": "postgres",
        "rows": count,
        "head": last_hash or ("0" * 64),
        "valid": bool(check["valid"]),
        "first_bad_seq": check["first_bad_seq"],
        "verified_rows": check["rows"],
    }


@router.get("/audit/status")
async def audit_status():
    if persist_enabled():
        try:
            return await _status_db()
        except Exception:
            return _status_mem()
    return _status_mem()


@router.get("/audit/export")
async def audit_export(limit: int = 1000, offset: int = 0):
    limit = max(1, min(int(limit), 5000))
    offset = max(0, int(offset))
    if persist_enabled():
        vault = await _ensure()
        async with vault.engine.connect() as conn:
            total = int(
                (await conn.execute(text("SELECT COUNT(*) FROM fusion_audit_log"))).scalar_one() or 0
            )
            rows = (
                await conn.execute(
                    text(
                        "SELECT seq, ts, user_id, org_id, conversation_id, message_id,"
                        " model, direction, entity_counts, policy_version,"
                        " vault_session_id, prev_hash, hash"
                        " FROM fusion_audit_log ORDER BY seq LIMIT :lim OFFSET :off"
                    ),
                    {"lim": limit, "off": offset},
                )
            ).mappings().all()
        out = []
        for r in rows:
            d = dict(r)
            d["entity_counts"] = json.loads(d["entity_counts"])
            out.append(d)
        return {
            "store": "postgres", "rows": out, "count": len(out),
            "total": total, "limit": limit, "offset": offset,
        }
    log = default_log()
    page = log.export()[offset:offset + limit]
    return {
        "store": "memory", "rows": page, "count": len(page),
        "total": len(log), "limit": limit, "offset": offset,
    }


@router.get("/vault/stats")
async def vault_stats(limit: int = 10):
    if not persist_enabled():
        return {"store": "memory", "detail": "in-memory vault exposes no stats"}
    vault = await _ensure()
    async with vault.engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT session_key, COUNT(*) AS n FROM fusion_vault_entries"
                    " GROUP BY session_key ORDER BY n DESC LIMIT :lim"
                ),
                {"lim": max(1, min(limit, 100))},
            )
        ).all()
    # Session keys embed user id + conversation id — expose a short digest only.
    return {
        "store": "postgres",
        "sessions": [
            {
                "session_key": hashlib.sha256(str(r[0]).encode("utf-8")).hexdigest()[:12],
                "tokens": int(r[1]),
            }
            for r in rows
        ],
    }


@router.get("/usage")
async def usage_summary():
    """Per-org provider token totals for PAYG attribution (no PII)."""
    if not persist_enabled():
        return {"store": "memory", "orgs": []}
    vault = await _ensure()
    async with vault.engine.connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT org_id, model, COUNT(*) AS requests,"
                    " COALESCE(SUM(prompt_tokens),0) AS prompt_tokens,"
                    " COALESCE(SUM(completion_tokens),0) AS completion_tokens"
                    " FROM fusion_usage GROUP BY org_id, model"
                    " ORDER BY org_id, model"
                )
            )
        ).all()
    return {
        "store": "postgres",
        "orgs": [
            {
                "org_id": r[0],
                "model": r[1],
                "requests": int(r[2]),
                "prompt_tokens": int(r[3]),
                "completion_tokens": int(r[4]),
            }
            for r in rows
        ],
    }


# ---------------------------------------------------------------------------
# org management
# ---------------------------------------------------------------------------


def _org_view(row: OrgRow) -> dict:
    return {
        "org_id": row.org_id,
        "display_name": row.display_name,
        "enabled": bool(row.enabled),
        "gateway_key_masked": row.gateway_key_masked or "****",
        "byok_configured": bool(row.byok_key_enc),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


async def _require_db() -> OrgStore:
    if not persist_enabled():
        raise GatewayError(503, "org management requires FUSION_DATABASE_URL", "server_error", "no_store")
    vault = await _ensure()
    store = OrgStore(vault.engine)
    await store.create_tables()
    return store


@router.get("/orgs")
async def list_orgs():
    store = await _require_db()
    async with store._maker() as db:
        rows = (await db.execute(select(OrgRow).order_by(OrgRow.org_id))).scalars().all()
    return {"store": "postgres", "orgs": [_org_view(r) for r in rows]}


class OrgCreate(BaseModel):
    org_id: str
    display_name: str = ""


@router.post("/orgs")
async def create_org(body: OrgCreate):
    store = await _require_db()
    row, key = await store.ensure_org(body.org_id.strip(), body.display_name.strip())
    # Reveal the key exactly once, as rotate does — otherwise a fresh org has no
    # usable credential until it is rotated (F15). Only hashes are stored, so an
    # already-existing org reveals nothing: rotate to get a fresh credential.
    return {**_org_view(row), "gateway_key": key}


@router.post("/orgs/{org_id}/rotate")
async def rotate_key(org_id: str):
    store = await _require_db()
    result = await store.rotate(org_id)
    if result is None:
        raise GatewayError(404, f"org {org_id!r} not found", "invalid_request_error", "org_not_found")
    _row, key = result
    # Return the NEW key exactly once. The admin side is where the operator
    # copies it into the customer's LibreChat apiKey.
    return {"org_id": org_id, "gateway_key": key}


class ByokBody(BaseModel):
    api_key: str


@router.put("/orgs/{org_id}/byok")
async def set_byok(org_id: str, body: ByokBody):
    store = await _require_db()
    row = await store.set_byok(org_id, body.api_key.strip())
    if row is None:
        raise GatewayError(404, f"org {org_id!r} not found", "invalid_request_error", "org_not_found")
    return _org_view(row)


@router.delete("/orgs/{org_id}/byok")
async def clear_byok(org_id: str):
    store = await _require_db()
    row = await store.set_byok(org_id, "")
    if row is None:
        raise GatewayError(404, f"org {org_id!r} not found", "invalid_request_error", "org_not_found")
    return _org_view(row)


@router.post("/orgs/{org_id}/enable")
async def enable_org(org_id: str):
    store = await _require_db()
    row = await store.set_enabled(org_id, True)
    if row is None:
        raise GatewayError(404, f"org {org_id!r} not found", "invalid_request_error", "org_not_found")
    return _org_view(row)


@router.post("/orgs/{org_id}/disable")
async def disable_org(org_id: str):
    store = await _require_db()
    row = await store.set_enabled(org_id, False)
    if row is None:
        raise GatewayError(404, f"org {org_id!r} not found", "invalid_request_error", "org_not_found")
    return _org_view(row)

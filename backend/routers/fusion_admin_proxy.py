"""Session-gated Fusion admin proxy.

The operator console (React, /app/fusion-admin) talks to /api/fusion/admin/*
with the user's existing JWT. This router checks the SAME admin gate the
product already uses (email in ADMIN_EMAILS) and forwards to the gateway's
/v1/admin/* surface IN-PROCESS, applying the FUSION_GATEWAY_KEY server-side.

The gateway key therefore never reaches the browser — the old paste-key
bootstrap page (/fusion-admin) remains only as an out-of-band escape hatch.
"""

from __future__ import annotations

import os

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..auth import get_current_user
from ..config import ADMIN_EMAILS
from gateway.main import app as gateway_app

router = APIRouter(prefix="/api/fusion/admin", tags=["fusion-admin"])

_TRANSPORT = httpx.ASGITransport(app=gateway_app)

# Whitelist of gateway admin paths the console may reach, and their methods.
_ALLOWED = {
    ("GET", "/audit/status"),
    ("GET", "/audit/export"),
    ("GET", "/vault/stats"),
    ("GET", "/usage"),
    ("GET", "/orgs"),
    ("POST", "/orgs"),
    ("POST", "/orgs/{org_id}/rotate"),
    ("PUT", "/orgs/{org_id}/byok"),
    ("DELETE", "/orgs/{org_id}/byok"),
    ("POST", "/orgs/{org_id}/enable"),
    ("POST", "/orgs/{org_id}/disable"),
}


def _require_admin(user=Depends(get_current_user)):
    if (user.email or "").lower() not in ADMIN_EMAILS:
        raise HTTPException(403, "Admin access required")
    return user


def _match(method: str, path: str) -> str | None:
    """Map a console path (with {org_id} placeholders) to a concrete gateway
    path. Returns the concrete path or None when not whitelisted."""
    parts = path.strip("/").split("/")
    for allowed_method, allowed in _ALLOWED:
        if allowed_method != method:
            continue
        a_parts = allowed.strip("/").split("/")
        if len(a_parts) != len(parts):
            continue
        concrete = []
        ok = True
        for a, p in zip(a_parts, parts):
            if a.startswith("{") and a.endswith("}"):
                if not p or "/" in p:
                    ok = False
                    break
                concrete.append(p)
            elif a == p:
                concrete.append(p)
            else:
                ok = False
                break
        if ok:
            return "/v1/admin/" + "/".join(concrete)
    return None


# ─── Sentry-backed error-log viewer (backend-local, NOT proxied) ────────────
# These two routes are served here, by the backend, and never touch the
# gateway allowlist above. They read the Sentry REST API server-side so the
# Sentry token stays out of the browser.

_SENTRY_BASE = "https://sentry.io/api/0"
_DEFAULT_PROJECT = "llmfusion-backend"


def _sentry_client() -> httpx.AsyncClient:
    """Seam for tests — patched to a recording stub in the conformance suite."""
    return httpx.AsyncClient(timeout=20)


def _sentry_conf() -> tuple[str, str, str] | None:
    """(token, org, project) or None when the deployment is unconfigured."""
    token = os.getenv("SENTRY_API_TOKEN", "").strip()
    org = os.getenv("SENTRY_ORG_SLUG", "").strip()
    if not token or not org:
        return None
    project = os.getenv("SENTRY_PROJECT_SLUG", "").strip() or _DEFAULT_PROJECT
    return token, org, project


async def _sentry_get(client: httpx.AsyncClient, token: str, url: str, **kwargs):
    try:
        r = await client.get(url, headers={"Authorization": f"Bearer {token}"}, **kwargs)
    except httpx.HTTPError:
        # Never echo the exception text — it can contain the request headers.
        raise HTTPException(502, "Sentry request failed")
    if r.status_code >= 400:
        raise HTTPException(502, f"Sentry returned {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise HTTPException(502, "Sentry returned a malformed response")


def _map_issue(raw: dict) -> dict:
    meta = raw.get("metadata") or {}
    return {
        "id": str(raw.get("id", "")),
        "shortId": raw.get("shortId", ""),
        "title": raw.get("title", "") or meta.get("type", "") or "(untitled)",
        "culprit": raw.get("culprit", "") or "",
        "level": raw.get("level", "") or "",
        "count": raw.get("count", 0),
        "userCount": raw.get("userCount", 0),
        "firstSeen": raw.get("firstSeen", ""),
        "lastSeen": raw.get("lastSeen", ""),
        "permalink": raw.get("permalink", ""),
        "type": meta.get("type", ""),
        "value": meta.get("value", ""),
    }


def _exception_summary(event: dict) -> list[dict]:
    """Trim the latest event down to an exception summary.

    Deliberately drops request bodies, headers, cookies, user context and
    every other entry type — only exception type/value and frame locations
    leave the server.
    """
    out: list[dict] = []
    for entry in event.get("entries") or []:
        if entry.get("type") != "exception":
            continue
        for value in ((entry.get("data") or {}).get("values") or []):
            frames = []
            for f in ((value.get("stacktrace") or {}).get("frames") or [])[-8:]:
                frames.append({
                    "filename": f.get("filename") or f.get("absPath") or "",
                    "function": f.get("function") or "",
                    "lineno": f.get("lineNo") or f.get("lineno") or None,
                })
            out.append({
                "type": value.get("type") or "",
                "value": value.get("value") or "",
                "frames": frames,
            })
    return out


@router.get("/errors")
async def list_errors(user=Depends(_require_admin)):
    conf = _sentry_conf()
    if conf is None:
        return {"configured": False, "issues": []}
    token, org, project = conf
    async with _sentry_client() as client:
        data = await _sentry_get(
            client, token,
            f"{_SENTRY_BASE}/projects/{org}/{project}/issues/",
            params={"query": "is:unresolved", "limit": 25},
        )
    issues = [_map_issue(i) for i in (data if isinstance(data, list) else [])]
    return {"configured": True, "project": project, "issues": issues}


@router.get("/errors/{issue_id}")
async def error_detail(issue_id: str, user=Depends(_require_admin)):
    conf = _sentry_conf()
    if conf is None:
        return {"configured": False}
    token, _org, _project = conf
    async with _sentry_client() as client:
        issue = await _sentry_get(client, token, f"{_SENTRY_BASE}/issues/{issue_id}/")
        event = await _sentry_get(
            client, token, f"{_SENTRY_BASE}/issues/{issue_id}/events/latest/"
        )
    return {
        "configured": True,
        "issue": _map_issue(issue if isinstance(issue, dict) else {}),
        "event": {
            "message": (event.get("message") or "") if isinstance(event, dict) else "",
            "metadata": (event.get("metadata") or {}) if isinstance(event, dict) else {},
            "exception": _exception_summary(event if isinstance(event, dict) else {}),
        },
    }


@router.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "DELETE"],
)
async def admin_proxy(path: str, request: Request, user=Depends(_require_admin)):
    target = _match(request.method, path)
    if target is None:
        raise HTTPException(404, "Unknown admin path")

    key = os.getenv("FUSION_GATEWAY_KEY", "")
    if not key:
        raise HTTPException(503, "Fusion gateway not configured on this deployment")

    body = await request.body()
    headers = {"Authorization": f"Bearer {key}"}
    if request.headers.get("content-type"):
        headers["Content-Type"] = request.headers["content-type"]

    query = f"?{request.url.query}" if request.url.query else ""
    async with httpx.AsyncClient(transport=_TRANSPORT, base_url="http://gw", timeout=60) as client:
        upstream = await client.send(
            client.build_request(request.method, target + query,
                                 headers=headers, content=body or None),
            stream=True,
        )
        resp_headers = {
            k: v for k, v in upstream.headers.items()
            if k.lower() in ("content-type",)
        }

        async def passthrough():
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()

        return StreamingResponse(
            passthrough(),
            status_code=upstream.status_code,
            headers=resp_headers,
        )

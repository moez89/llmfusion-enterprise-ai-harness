"""Session-gated Fusion admin proxy tests.

The proxy applies FUSION_GATEWAY_KEY server-side and gates on ADMIN_EMAILS,
so the browser never sees the gateway key.
"""

import httpx
import pytest
import pytest_asyncio

from backend.auth import get_current_user
from backend.main import app as backend_app
from gateway.persist import reset_persist


class AdminUser:
    id = "admin-1"
    email = "support@llmfusion.app"  # in default ADMIN_EMAILS
    is_active = True


class PlainUser:
    id = "user-9"
    email = "someone@example.com"
    is_active = True


@pytest_asyncio.fixture
async def client_for(tmp_path, monkeypatch):
    monkeypatch.setenv("FUSION_DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/admin.db")
    reset_persist()
    made = []

    async def make(user):
        backend_app.dependency_overrides[get_current_user] = lambda: user
        transport = httpx.ASGITransport(app=backend_app)
        c = httpx.AsyncClient(transport=transport, base_url="http://test")
        made.append(c)
        return c

    yield make
    backend_app.dependency_overrides.clear()
    for c in made:
        await c.aclose()
    from gateway import persist as pmod

    if pmod._engine is not None:
        await pmod._engine.dispose()
    reset_persist()


@pytest.mark.asyncio
async def test_non_admin_gets_403(client_for):
    c = await client_for(PlainUser())
    r = await c.get("/api/fusion/admin/audit/status")
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_admin_reaches_audit_status(client_for):
    c = await client_for(AdminUser())
    r = await c.get("/api/fusion/admin/audit/status")
    assert r.status_code == 200
    body = r.json()
    assert body["store"] in ("memory", "postgres")


@pytest.mark.asyncio
async def test_whitelist_blocks_unknown_paths(client_for):
    c = await client_for(AdminUser())
    r = await c.get("/api/fusion/admin/../../secrets")
    assert r.status_code in (404, 400)
    r2 = await c.get("/api/fusion/admin/nope/nothing")
    assert r2.status_code == 404


@pytest.mark.asyncio
async def test_org_crud_roundtrip_via_session(client_for):
    c = await client_for(AdminUser())
    r = await c.post("/api/fusion/admin/orgs", json={"org_id": "sessorg", "display_name": "S"})
    assert r.status_code == 200
    masked = r.json()["gateway_key_masked"]
    assert masked.startswith("fgk_")
    # create reveals the real key exactly once, like rotate (F15)
    assert r.json()["gateway_key"].startswith("fgk_")

    r = await c.get("/api/fusion/admin/orgs")
    assert any(o["org_id"] == "sessorg" for o in r.json()["orgs"])

    r = await c.post("/api/fusion/admin/orgs/sessorg/rotate")
    assert r.status_code == 200
    assert r.json()["gateway_key"].startswith("fgk_")


# ─── Sentry-backed error-log viewer (WP-6 / F19) ────────────────────────────


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class _FakeClient:
    """Stands in for httpx.AsyncClient; records the URLs the router fetches."""

    routes: dict = {}
    calls: list = []

    def __init__(self, *a, **kw):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, url, headers=None, params=None):
        _FakeClient.calls.append((url, params, headers))
        return _FakeResponse(_FakeClient.routes[url])


_ISSUE = {
    "id": "42",
    "shortId": "LLM-1",
    "title": "ZeroDivisionError: division by zero",
    "culprit": "backend.council in stage3",
    "level": "error",
    "count": 7,
    "userCount": 2,
    "lastSeen": "2026-08-24T10:00:00Z",
    "firstSeen": "2026-08-20T10:00:00Z",
    "permalink": "https://sentry.io/x/42/",
    "metadata": {"type": "ZeroDivisionError", "value": "division by zero"},
}

_EVENT = {
    "message": "boom",
    "metadata": {"type": "ZeroDivisionError"},
    "entries": [
        {
            "type": "request",
            "data": {
                "data": {"password": "hunter2"},
                "headers": [["Authorization", "Bearer supersecret"]],
            },
        },
        {
            "type": "exception",
            "data": {
                "values": [
                    {
                        "type": "ZeroDivisionError",
                        "value": "division by zero",
                        "stacktrace": {
                            "frames": [
                                {"filename": "council.py", "function": "stage3", "lineNo": 12},
                            ]
                        },
                    }
                ]
            },
        },
    ],
}


@pytest.fixture
def sentry_env(monkeypatch):
    monkeypatch.setenv("SENTRY_API_TOKEN", "sntrys_secret")
    monkeypatch.setenv("SENTRY_ORG_SLUG", "ins")
    monkeypatch.delenv("SENTRY_PROJECT_SLUG", raising=False)
    _FakeClient.calls = []
    _FakeClient.routes = {
        "https://sentry.io/api/0/projects/ins/llmfusion-backend/issues/": [_ISSUE],
        "https://sentry.io/api/0/issues/42/": _ISSUE,
        "https://sentry.io/api/0/issues/42/events/latest/": _EVENT,
    }
    monkeypatch.setattr(
        "backend.routers.fusion_admin_proxy._sentry_client", _FakeClient
    )


@pytest.mark.asyncio
async def test_errors_unconfigured_returns_configured_false(client_for, monkeypatch):
    monkeypatch.delenv("SENTRY_API_TOKEN", raising=False)
    monkeypatch.delenv("SENTRY_ORG_SLUG", raising=False)
    c = await client_for(AdminUser())
    r = await c.get("/api/fusion/admin/errors")
    assert r.status_code == 200
    assert r.json()["configured"] is False


@pytest.mark.asyncio
async def test_errors_non_admin_gets_403(client_for, sentry_env):
    c = await client_for(PlainUser())
    assert (await c.get("/api/fusion/admin/errors")).status_code == 403
    assert (await c.get("/api/fusion/admin/errors/42")).status_code == 403


@pytest.mark.asyncio
async def test_errors_list_maps_issues(client_for, sentry_env):
    c = await client_for(AdminUser())
    r = await c.get("/api/fusion/admin/errors")
    assert r.status_code == 200
    body = r.json()
    assert body["configured"] is True
    assert body["project"] == "llmfusion-backend"
    issue = body["issues"][0]
    assert issue["title"] == "ZeroDivisionError: division by zero"
    assert issue["culprit"] == "backend.council in stage3"
    assert issue["level"] == "error"
    assert issue["count"] == 7
    assert issue["lastSeen"] == "2026-08-24T10:00:00Z"
    # the unresolved query is what we ask Sentry for
    url, params, headers = _FakeClient.calls[0]
    assert params == {"query": "is:unresolved", "limit": 25}
    assert headers["Authorization"].startswith("Bearer ")
    # and the token never comes back out
    assert "sntrys_secret" not in r.text


@pytest.mark.asyncio
async def test_error_detail_trims_event(client_for, sentry_env):
    c = await client_for(AdminUser())
    r = await c.get("/api/fusion/admin/errors/42")
    assert r.status_code == 200
    body = r.json()
    assert body["issue"]["id"] == "42"
    exc = body["event"]["exception"]
    assert exc[0]["type"] == "ZeroDivisionError"
    assert exc[0]["frames"][0]["function"] == "stage3"
    # request bodies/headers are never relayed
    assert "hunter2" not in r.text
    assert "supersecret" not in r.text
    assert "headers" not in r.text


@pytest.mark.asyncio
async def test_errors_upstream_failure_is_502(client_for, sentry_env, monkeypatch):
    class Failing(_FakeClient):
        async def get(self, url, headers=None, params=None):
            return _FakeResponse({"detail": "nope"}, status_code=403)

    monkeypatch.setattr(
        "backend.routers.fusion_admin_proxy._sentry_client", Failing
    )
    c = await client_for(AdminUser())
    r = await c.get("/api/fusion/admin/errors")
    assert r.status_code == 502
    assert "sntrys_secret" not in r.text

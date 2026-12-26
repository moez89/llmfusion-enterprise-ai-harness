"""Admin endpoint tests (in-memory store path; DB path covered by persist tests)."""

import pytest

from gateway import vault as vmod
from gateway.audit import default_log, reset_default

AUTH = {"Authorization": "Bearer test-gateway-key"}
CHAT = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_admin"}


@pytest.fixture(autouse=True)
def isolate():
    old = vmod._SECRET
    vmod.set_secret(b"admin-secret")
    reset_default()
    yield
    vmod.set_secret(old)
    reset_default()


@pytest.mark.asyncio
async def test_audit_status_memory(client):
    r = await client.get("/v1/admin/audit/status", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["store"] == "memory"
    assert body["rows"] == 0
    assert body["valid"] is True


@pytest.mark.asyncio
async def test_audit_export_after_chat(client):
    def luhn(payload):
        total = 0
        for i, ch in enumerate(reversed(payload)):
            d = int(ch)
            if i % 2 == 0:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        return payload + str((10 - total % 10) % 10)

    eid = luhn("78419901234567")
    chat = await client.post(
        "/v1/chat/completions",
        headers={**CHAT, "X-LibreChat-Conversation-Id": "c-adm"},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"ID {eid}"}],
            "stream": False,
        },
    )
    assert chat.status_code == 200

    r = await client.get("/v1/admin/audit/export", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 2  # inbound + outbound
    assert body["total"] == 2
    assert body["limit"] == 1000 and body["offset"] == 0
    row = body["rows"][0]
    assert row["direction"] == "inbound"
    assert body["rows"][1]["direction"] == "outbound"
    assert row["entity_counts"].get("AE_EMIRATES_ID") == 1
    # the raw ID must never appear anywhere in the export
    assert eid not in str(body)


@pytest.mark.asyncio
async def test_admin_requires_key(client):
    r = await client.get("/v1/admin/audit/status")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_audit_export_pagination(client):
    log = default_log()
    for i in range(25):
        log.append(user_id=f"u{i}", model="direct", direction="inbound")

    r = await client.get("/v1/admin/audit/export?limit=10&offset=5", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 25
    assert body["count"] == 10
    assert body["limit"] == 10 and body["offset"] == 5
    assert body["rows"][0]["user_id"] == "u5"

    # limit is clamped to the 5000 ceiling, offset floors at 0
    r2 = await client.get("/v1/admin/audit/export?limit=99999&offset=-3", headers=AUTH)
    assert r2.json()["limit"] == 5000
    assert r2.json()["offset"] == 0
    assert r2.json()["count"] == 25


@pytest.mark.asyncio
async def test_vault_stats_memory_shape(client):
    r = await client.get("/v1/admin/vault/stats", headers=AUTH)
    assert r.status_code == 200
    assert r.json()["store"] == "memory"

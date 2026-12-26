"""WP-3: per-org gateway keys are actually enforced (finding F3).

The bearer key — not the X-LibreChat-Org-Id header — decides which org a
request belongs to. Org keys are stored hashed; rotate/disable take effect on
the next request; org keys never reach /v1/admin/*.
"""

import hashlib

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text

from gateway.persist import reset_persist

CHAT_URL = "/v1/chat/completions"
SHARED = "test-gateway-key"


def auth(key: str) -> dict:
    return {"Authorization": f"Bearer {key}", "X-LibreChat-User-Id": "u_org"}


@pytest_asyncio.fixture
async def gw(tmp_path, monkeypatch):
    dbpath = tmp_path / "orgauth.db"
    monkeypatch.setenv("FUSION_DATABASE_URL", f"sqlite+aiosqlite:///{dbpath.as_posix()}")
    monkeypatch.setenv("FUSION_VAULT_KEY", "org-auth-secret")
    reset_persist()

    from gateway.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        c.dbpath = dbpath
        yield c

    from gateway import persist as pmod

    if pmod._engine is not None:
        await pmod._engine.dispose()
    reset_persist()


async def make_org(c, org_id: str) -> str:
    r = await c.post(
        "/v1/admin/orgs",
        headers={"Authorization": f"Bearer {SHARED}"},
        json={"org_id": org_id, "display_name": org_id},
    )
    assert r.status_code == 200, r.text
    key = r.json()["gateway_key"]
    assert key.startswith("fgk_")
    return key


async def chat(c, key: str, **headers):
    return await c.post(
        CHAT_URL,
        headers={**auth(key), **headers},
        json={"model": "direct", "messages": [{"role": "user", "content": "hi"}], "stream": False},
    )


async def audit_orgs(c) -> set[str]:
    r = await c.get("/v1/admin/audit/export", headers={"Authorization": f"Bearer {SHARED}"})
    assert r.status_code == 200
    return {row["org_id"] for row in r.json()["rows"]}


@pytest.mark.asyncio
async def test_shared_key_acts_as_default_org(gw):
    assert (await chat(gw, SHARED)).status_code == 200
    assert await audit_orgs(gw) == {"default"}


@pytest.mark.asyncio
async def test_org_key_authenticates_its_own_org(gw):
    key = await make_org(gw, "acme")
    assert (await chat(gw, key)).status_code == 200
    assert await audit_orgs(gw) == {"acme"}


@pytest.mark.asyncio
async def test_unknown_key_is_rejected(gw):
    r = await chat(gw, "fgk_not-a-real-key")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


@pytest.mark.asyncio
async def test_disable_then_enable(gw):
    key = await make_org(gw, "acme")
    admin = {"Authorization": f"Bearer {SHARED}"}
    assert (await gw.post("/v1/admin/orgs/acme/disable", headers=admin)).status_code == 200
    r = await chat(gw, key)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "org_disabled"
    assert (await gw.post("/v1/admin/orgs/acme/enable", headers=admin)).status_code == 200
    assert (await chat(gw, key)).status_code == 200


@pytest.mark.asyncio
async def test_rotate_invalidates_old_key(gw):
    old = await make_org(gw, "acme")
    r = await gw.post("/v1/admin/orgs/acme/rotate", headers={"Authorization": f"Bearer {SHARED}"})
    new = r.json()["gateway_key"]
    assert new != old
    assert (await chat(gw, old)).status_code == 401
    assert (await chat(gw, new)).status_code == 200


@pytest.mark.asyncio
async def test_org_header_cannot_switch_org(gw, monkeypatch):
    await make_org(gw, "acme")
    seen: list[str] = []

    from gateway.org_store import OrgStore

    async def spy(self, org_id):
        seen.append(org_id)
        return None

    monkeypatch.setattr(OrgStore, "byok_key_for", spy)

    r = await chat(gw, SHARED, **{"X-LibreChat-Org-Id": "acme"})
    assert r.status_code == 200
    assert seen == ["default"]  # BYOK resolved for the authenticated org
    assert await audit_orgs(gw) == {"default"}


@pytest.mark.asyncio
async def test_org_key_rejected_on_admin_api(gw):
    key = await make_org(gw, "acme")
    r = await gw.get("/v1/admin/orgs", headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_models_endpoint_accepts_org_key(gw):
    key = await make_org(gw, "acme")
    r = await gw.get("/v1/models", headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_legacy_plaintext_row_is_migrated_on_lookup(gw):
    await make_org(gw, "legacy")
    legacy_key = "fgk_legacy-plaintext-key-000000000000"
    sync = create_engine(f"sqlite:///{gw.dbpath.as_posix()}")
    with sync.begin() as conn:
        conn.execute(
            text(
                "UPDATE fusion_orgs SET gateway_key=:k, gateway_key_hash=NULL,"
                " gateway_key_masked=NULL WHERE org_id='legacy'"
            ),
            {"k": legacy_key},
        )

    assert (await chat(gw, legacy_key)).status_code == 200

    with sync.connect() as conn:
        row = conn.execute(
            text("SELECT gateway_key, gateway_key_hash FROM fusion_orgs WHERE org_id='legacy'")
        ).one()
    assert row[0] == ""  # plaintext blanked
    assert row[1] == hashlib.sha256(legacy_key.encode()).hexdigest()
    # and the migrated key keeps working through the hash path
    assert (await chat(gw, legacy_key)).status_code == 200

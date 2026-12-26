"""Audit full-chain verifier + per-org usage metering tests (SQLite)."""

import pytest
import pytest_asyncio

from gateway import vault as vmod
from gateway.persist import (
    audit_append_p,
    reset_persist,
    usage_record_p,
    verify_chain_p,
)


@pytest_asyncio.fixture(autouse=True)
async def env_secret(monkeypatch):
    old_secret = vmod._SECRET
    vmod.set_secret(b"verify-secret")
    monkeypatch.setenv("FUSION_VAULT_KEY", "verify-secret")
    import tempfile, os

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("FUSION_DATABASE_URL", f"sqlite+aiosqlite:///{path}")
    reset_persist()
    yield
    vmod.set_secret(old_secret)
    from gateway import persist as pmod

    if pmod._engine is not None:
        await pmod._engine.dispose()
    reset_persist()
    try:
        os.unlink(path)
    except PermissionError:
        pass  # Windows handle lag — temp file cleaned by OS later


@pytest.mark.asyncio
async def test_verify_chain_valid_from_genesis():
    await audit_append_p(user_id="u1", model="direct", direction="inbound")
    await audit_append_p(user_id="u2", model="direct", direction="inbound")
    check = await verify_chain_p()
    assert check["valid"] is True
    assert check["rows"] == 2
    assert check["first_bad_seq"] is None


@pytest.mark.asyncio
async def test_verify_chain_detects_tamper():
    await audit_append_p(user_id="u1", model="direct", direction="inbound")
    await audit_append_p(user_id="u2", model="direct", direction="inbound")

    # tamper: rewrite a stored entity_counts without recomputing the hash
    from gateway.persist import _ensure
    from sqlalchemy import text

    vault = await _ensure()
    async with vault.engine.begin() as conn:
        await conn.execute(
            text("UPDATE fusion_audit_log SET entity_counts=:ec WHERE seq=1"),
            {"ec": '{"EMAIL":9}'},
        )
    check = await verify_chain_p()
    assert check["valid"] is False
    assert check["first_bad_seq"] == 1


@pytest.mark.asyncio
async def test_usage_rows_accumulate_per_org():
    await usage_record_p(org_id="acme", user_id="u1", model="direct",
                         prompt_tokens=10, completion_tokens=5)
    await usage_record_p(org_id="acme", user_id="u1", model="direct",
                         prompt_tokens=20, completion_tokens=7)
    await usage_record_p(org_id="beta", user_id="u2", model="council-quick",
                         prompt_tokens=100, completion_tokens=50)

    from gateway.persist import _ensure
    from sqlalchemy import text

    vault = await _ensure()
    async with vault.engine.connect() as conn:
        rows = (await conn.execute(
            text("SELECT org_id, SUM(prompt_tokens), SUM(completion_tokens)"
                 " FROM fusion_usage GROUP BY org_id ORDER BY org_id")
        )).all()
    assert [(r[0], r[1], r[2]) for r in rows] == [("acme", 30, 12), ("beta", 100, 50)]


@pytest.mark.asyncio
async def test_usage_failure_never_raises(monkeypatch):
    # no database configured at all: _ensure() raises, metering must swallow
    reset_persist()
    monkeypatch.setenv("FUSION_DATABASE_URL", "")
    await usage_record_p(org_id="x", user_id="y", model="direct",
                         prompt_tokens=1, completion_tokens=1)  # no exception

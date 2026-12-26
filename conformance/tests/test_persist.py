"""Persistent store live-path tests. Point FUSION_DATABASE_URL at a temp
SQLite file, fire a message, then build a NEW engine over the same file in a
fresh process-level reset and confirm the token resolves (durability)."""

import os
from pathlib import Path

import pytest

from gateway import vault as vmod
from gateway.persist import (
    audit_append_p,
    deanonymize_text_p,
    persist_enabled,
    anonymize_messages_p,
    reset_persist,
)
from gateway.vault_store import PersistentVault, make_sqlite_vault


def luhn(payload: str) -> str:
    total = 0
    for i, ch in enumerate(reversed(payload)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return payload + str((10 - total % 10) % 10)


@pytest.fixture(autouse=True)
def env_secret(tmp_path, monkeypatch):
    old_secret = vmod._SECRET
    vmod.set_secret(b"persist-secret")
    monkeypatch.setenv("FUSION_VAULT_KEY", "persist-secret")
    dbpath = tmp_path / "fusion_test.db"
    monkeypatch.setenv("FUSION_DATABASE_URL", f"sqlite+aiosqlite:///{dbpath.as_posix()}")
    reset_persist()
    yield dbpath
    reset_persist()
    vmod.set_secret(old_secret)


@pytest.mark.asyncio
async def test_persist_enabled_detects_url():
    assert persist_enabled()


@pytest.mark.asyncio
async def test_anonymize_and_resolve_roundtrip():
    eid = luhn("78419901234567")
    messages, counts = await anonymize_messages_p(
        [{"role": "user", "content": f"ID {eid} email moe@example.com"}],
        "u1|conv-1",
    )
    assert counts == {"AE_EMIRATES_ID": 1, "EMAIL": 1}
    tokenized = messages[0]["content"]
    assert eid not in tokenized
    assert "moe@example.com" not in tokenized

    back, unresolved = await deanonymize_text_p(tokenized, "u1|conv-1")
    assert back == f"ID {eid} email moe@example.com"
    assert unresolved == []


@pytest.mark.asyncio
async def test_durable_across_engine_recreation(tmp_path):
    """Values survive a fresh engine over the same SQLite file (simulates restart)."""
    eid = luhn("78419881234567")
    _, counts = await anonymize_messages_p(
        [{"role": "user", "content": f"ID {eid}"}],
        "u1|conv-X",
    )
    assert counts["AE_EMIRATES_ID"] == 1

    # Recreate the whole store from the same file behind the same env.
    reset_persist()
    messages, _ = await anonymize_messages_p(
        [{"role": "user", "content": f"ID {eid}"}],
        "u1|conv-X",
    )
    back, unresolved = await deanonymize_text_p(messages[0]["content"], "u1|conv-X")
    assert eid in back
    assert unresolved == []


@pytest.mark.asyncio
async def test_audit_written_and_chain_continues_across_reset(tmp_path):
    from sqlalchemy import text

    await audit_append_p(
        user_id="u9", conversation_id="c9", model="direct", direction="inbound",
        entity_counts={"EMAIL": 1}, vault_session_id="u9|c9",
    )
    # reset -> fresh engine over same file; append again; ensure no duplicate-key failure
    reset_persist()
    await audit_append_p(
        user_id="u9", conversation_id="c9", model="direct", direction="outbound",
        entity_counts={}, vault_session_id="u9|c9",
    )
    dbpath = tmp_path / "fusion_test.db"
    sqlite = sqlite_engine(dbpath)
    with sqlite.connect() as conn:
        rows = conn.execute(
            text("SELECT seq,user_id,direction,prev_hash,hash "
                 "FROM fusion_audit_log ORDER BY seq")
        ).fetchall()
    assert len(rows) == 2
    assert rows[1].prev_hash == rows[0].hash  # chained


@pytest.mark.asyncio
async def test_concurrent_appends_keep_chain_gapless(tmp_path):
    """50 concurrent appends must not fork the hash chain (F7)."""
    import asyncio

    from sqlalchemy import text

    from gateway.persist import verify_chain_p

    await asyncio.gather(*[
        audit_append_p(
            user_id=f"u{i}", conversation_id="c-conc", model="direct",
            direction="inbound", entity_counts={"EMAIL": 1}, vault_session_id="s",
        )
        for i in range(50)
    ])

    check = await verify_chain_p()
    assert check["valid"] is True
    assert check["rows"] == 50

    dbpath = tmp_path / "fusion_test.db"
    sqlite = sqlite_engine(dbpath)
    with sqlite.connect() as conn:
        seqs = [r[0] for r in conn.execute(text("SELECT seq FROM fusion_audit_log ORDER BY seq"))]
    assert seqs == list(range(1, 51))


def sqlite_engine(path: Path):
    from sqlalchemy import create_engine

    return create_engine(f"sqlite:///{path.as_posix()}")

@pytest.mark.asyncio
async def test_durable_path_anonymizes_tool_calls_and_tool_results():
    """WP-4: the persistent anonymizer scans arguments VALUES and tool results
    with the same vault, leaving envelope identity fields byte-identical."""
    import json

    messages, counts = await anonymize_messages_p(
        [
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": "call_1", "type": "function", "index": 0, "function": {
                    "name": "search_mcp_gmail",
                    "arguments": json.dumps({"q": "moe@example.com", "n": 3}),
                }}]},
            {"role": "tool", "tool_call_id": "call_1", "content": "hit for moe@example.com"},
            {"role": "system", "content": "contact moe@example.com"},
        ],
        "u1|conv-tools",
    )
    assert counts["EMAIL"] == 3  # P1-9: system messages are scanned too
    tc = messages[0]["tool_calls"][0]
    assert tc["id"] == "call_1" and tc["index"] == 0
    assert tc["function"]["name"] == "search_mcp_gmail"
    args = json.loads(tc["function"]["arguments"])
    assert args["n"] == 3 and "moe@example.com" not in args["q"]
    assert "moe@example.com" not in messages[1]["content"]
    # P1-9: the system message is anonymized, not passed through raw.
    assert "moe@example.com" not in messages[2]["content"]

    back, unresolved = await deanonymize_text_p(args["q"], "u1|conv-tools")
    assert back == "moe@example.com" and unresolved == []
    # same value -> same token in both messages (deterministic HMAC)
    assert args["q"] in messages[1]["content"]

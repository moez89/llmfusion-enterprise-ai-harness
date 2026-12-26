import pytest

from gateway import vault as vmod
from gateway.audit import default_log, reset_default


AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_live"}
CONV = {"X-LibreChat-Conversation-Id": "conv-77"}


@pytest.fixture(autouse=True)
def fresh_secret():
    old = vmod._SECRET
    vmod.set_secret(b"test-secret")
    reset_default()
    yield
    vmod.set_secret(old)
    reset_default()


def luhn_cd(payload: str) -> str:
    total = 0
    for i, ch in enumerate(reversed(payload)):
        d = int(ch)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


@pytest.mark.asyncio
async def test_live_path_tokens_never_contain_pii(client):
    eid = "78419901234567" + luhn_cd("78419901234567")
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"My Emirates ID is {eid}, email me at moe@example.com"}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    content = r.json()["choices"][0]["message"]["content"]
    assert eid not in content
    assert "moe@example.com" not in content
    assert "scanned: 2" in content  # detector counted both


@pytest.mark.asyncio
async def test_clean_message_reports_zero_scanned(client):
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": "What is the capital of Oman?"}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    content = r.json()["choices"][0]["message"]["content"]
    assert "scanned" not in content  # no PII -> no scan notice, plain stub


@pytest.mark.asyncio
async def test_streaming_path_also_scans(client):
    eid = "78419881234567" + luhn_cd("78419881234567")
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"ID: {eid}"}],
            "stream": True,
        },
    )
    assert r.status_code == 200
    body = r.text
    assert eid not in body          # PII never enters the SSE stream
    assert "scanned: 1" in body


@pytest.mark.asyncio
async def test_system_messages_are_scanned_too(client):
    """SECURITY FIX (audit P1-9): system role used to bypass the anonymizer
    entirely — an attacker (or a careless template) could exfiltrate PII by
    parking it in a system message. System messages are now scanned and
    anonymized like every other role."""
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={
            "model": "direct",
            "messages": [
                {"role": "system", "content": "Support email is help@llmfusion.example"},
                {"role": "user", "content": "hi"},
            ],
            "stream": False,
        },
    )
    assert r.status_code == 200
    content = r.json()["choices"][0]["message"]["content"]
    assert "help@llmfusion.example" not in content  # system email anonymized
    assert "scanned: 1" in content  # system email counted by the detector


@pytest.mark.asyncio
async def test_session_isolation_between_conversations(client):
    """Same PII in two conversations: tokens identical (deterministic) but each
    session resolves independently — no cross-conversation leakage possible."""
    eid = "78419701234567" + luhn_cd("78419701234567")
    for conv in ("conv-A", "conv-B"):
        r = await client.post(
            "/v1/chat/completions",
            headers={**AUTH, "X-LibreChat-Conversation-Id": conv},
            json={
                "model": "direct",
                "messages": [{"role": "user", "content": f"ID {eid}"}],
                "stream": False,
            },
        )
        assert r.status_code == 200
        assert eid not in r.json()["choices"][0]["message"]["content"]


@pytest.mark.asyncio
async def test_title_call_without_conversation_id_still_works(client):
    """Title calls carry empty conversation headers — adhoc session used."""
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,  # no conversation id header
        json={
            "model": "fusion-title",
            "messages": [{"role": "user", "content": "Summarize chat about ID 78419901234567"}],
            "stream": False,
        },
    )
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_audit_row_written_without_pii_values(client):
    eid = "78419901234567" + luhn_cd("78419901234567")
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV, "X-LibreChat-Message-Id": "msg-9"},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"My Emirates ID is {eid}, email moe@example.com"}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    log = default_log()
    # one inbound row + one outbound row (F16)
    assert len(log) == 2
    assert log.verify()
    row = log.export()[0]
    assert row["user_id"] == "u_live"
    assert row["conversation_id"] == "conv-77"
    assert row["message_id"] == "msg-9"
    assert row["model"] == "direct"
    assert row["direction"] == "inbound"
    assert row["entity_counts"].get("EMAIL") == 1
    assert row["entity_counts"].get("AE_EMIRATES_ID") == 1
    assert eid not in str(row)
    assert "moe@example.com" not in str(row)

    out_row = log.export()[1]
    assert out_row["direction"] == "outbound"
    assert out_row["model"] == "direct"
    assert set(out_row["entity_counts"]) == {"resolved", "unresolved"}
    assert eid not in str(out_row)
    assert "moe@example.com" not in str(out_row)

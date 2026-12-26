"""Mid-stream failure handling (F8) and usage-chunk detection (F13)."""

import json

import pytest

from gateway import vault as vmod
from gateway.audit import reset_default

AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_err"}
CONV = {"X-LibreChat-Conversation-Id": "conv-err"}

SECRET_DETAIL = "kaboom-internal-detail-42"


@pytest.fixture(autouse=True)
def isolate():
    old = vmod._SECRET
    vmod.set_secret(b"stream-secret")
    reset_default()
    yield
    vmod.set_secret(old)
    reset_default()


def _parse(sse: str) -> list[dict]:
    out = []
    for line in sse.split("\n\n"):
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        if payload == "[DONE]":
            continue
        out.append(json.loads(payload))
    return out


def _assert_graceful_tail(text: str):
    assert text.rstrip().endswith("data: [DONE]")
    assert SECRET_DETAIL not in text
    assert "Traceback" not in text
    chunks = _parse(text)
    finishes = [c for c in chunks if c.get("choices") and c["choices"][0].get("finish_reason")]
    assert finishes and finishes[-1]["choices"][0]["finish_reason"] == "stop"
    assert any(isinstance(c.get("usage"), dict) for c in chunks)


@pytest.mark.asyncio
async def test_provider_stream_failure_ends_gracefully(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    async def boom(payload, api_key=None):
        yield {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "par"}, "finish_reason": None}]}
        yield {"choices": [{"index": 0, "delta": {"content": "tial"}, "finish_reason": None}]}
        raise RuntimeError(f"provider error 503 {SECRET_DETAIL}")

    monkeypatch.setattr("gateway.routers.chat.openrouter_stream", boom)

    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={"model": "direct", "messages": [{"role": "user", "content": "hi"}], "stream": True},
    )
    assert r.status_code == 200
    _assert_graceful_tail(r.text)
    contents = [
        c["choices"][0]["delta"].get("content", "")
        for c in _parse(r.text) if c.get("choices") and "delta" in c["choices"][0]
    ]
    assert "".join(contents).startswith("partial")
    assert "error occurred" in r.text


@pytest.mark.asyncio
async def test_council_stream_failure_ends_gracefully(client, monkeypatch):
    async def boom(model, messages, heartbeat_s=15):
        yield "heartbeat", {"id": "heartbeat", "object": "chat.completion.chunk", "choices": []}
        raise RuntimeError(f"council blew up {SECRET_DETAIL}")

    monkeypatch.setattr("gateway.routers.chat.council_events", boom)

    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={"model": "council-quick", "messages": [{"role": "user", "content": "hi"}], "stream": True},
    )
    assert r.status_code == 200
    _assert_graceful_tail(r.text)


@pytest.mark.asyncio
async def test_stream_failure_still_writes_outbound_audit(client, monkeypatch):
    from gateway.audit import default_log

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    async def boom(payload, api_key=None):
        yield {"choices": [{"index": 0, "delta": {"content": "x"}, "finish_reason": None}]}
        raise RuntimeError(SECRET_DETAIL)

    monkeypatch.setattr("gateway.routers.chat.openrouter_stream", boom)
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={"model": "direct", "messages": [{"role": "user", "content": "hi"}], "stream": True},
    )
    assert r.status_code == 200
    directions = [row["direction"] for row in default_log().export()]
    assert directions == ["inbound", "outbound"]


@pytest.mark.asyncio
async def test_usage_chunk_detection_ignores_the_word_usage(monkeypatch):
    from gateway.routers import chat as chat_mod

    recorded = []

    async def fake_record(**kw):
        recorded.append(kw)

    monkeypatch.setattr(chat_mod, "persist_enabled", lambda: True)
    monkeypatch.setattr(chat_mod, "usage_record_p", fake_record)

    async def src():
        yield chat_mod._sse({"choices": [{"index": 0, "delta": {"content": "token usage is tricky"}, "finish_reason": None}]})
        yield chat_mod._sse({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
        yield chat_mod._sse({"choices": [], "usage": {"prompt_tokens": 11, "completion_tokens": 7}})
        yield "data: [DONE]\n\n"

    out = [s async for s in chat_mod._with_usage_metering(src(), "org", "user", "direct")]
    assert out[-1] == "data: [DONE]\n\n"
    assert len(recorded) == 1
    assert recorded[0]["prompt_tokens"] == 11
    assert recorded[0]["completion_tokens"] == 7

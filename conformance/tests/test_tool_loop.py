"""G8 — full tool-loop support (WP-4).

Round trip: user PII -> tokens -> provider tool_calls carrying tokens ->
de-anonymized arguments on the wire to LibreChat; echoed assistant tool_calls
and role:"tool" results re-anonymized before the provider sees them.
"""

import json

import pytest

from gateway import vault as vmod
from gateway.audit import default_log, reset_default
from gateway.envelope import StreamTransformer
from gateway.pipeline import anonymize_messages, deanonymize_text, registry, session_key_for
from gateway.provider import build_provider_payload, deanonymize_arguments

AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_tool"}
EMAIL = "moe@example.com"
PHONE = "+971501234567"
TOKEN_RE = __import__("re").compile(r"<[A-Z]{1,3}_[0-9A-F]{12}>")

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_mcp_gmail",
            "description": "Search mail",
            "parameters": {"type": "object", "properties": {"q": {"type": "string"}}},
        },
    }
]


@pytest.fixture(autouse=True)
def isolate():
    old = vmod._SECRET
    vmod.set_secret(b"tool-loop-secret")
    registry().sessions.clear()
    reset_default()
    yield
    vmod.set_secret(old)
    registry().sessions.clear()
    reset_default()


def _parse(sse: str) -> list:
    out = []
    for block in sse.split("\n\n"):
        line = block.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        out.append("[DONE]" if payload == "[DONE]" else json.loads(payload))
    return out


def _assert_envelope_valid(sse: str) -> list:
    items = _parse(sse)
    assert items[-1] == "[DONE]"
    chunks = items[:-1]
    for c in chunks:
        assert isinstance(c, dict) and isinstance(c.get("choices"), list)
    assert any(isinstance(c.get("usage"), dict) for c in chunks)
    finishes = [c for c in chunks if c["choices"] and c["choices"][0].get("finish_reason")]
    assert len(finishes) == 1
    return chunks


def _merged_tool_calls(chunks: list) -> dict:
    """Merge emitted tool-call fragments back the way LibreChat does."""
    merged: dict[int, dict] = {}
    for c in chunks:
        for choice in c["choices"]:
            for tc in (choice.get("delta") or {}).get("tool_calls") or []:
                cur = merged.setdefault(tc["index"], {"id": "", "name": "", "arguments": "", "type": ""})
                if tc.get("id"):
                    cur["id"] = tc["id"]
                if tc.get("type"):
                    cur["type"] = tc["type"]
                fn = tc.get("function") or {}
                if fn.get("name"):
                    cur["name"] = fn["name"]
                cur["arguments"] += fn.get("arguments") or ""
    return merged


def _scripted_provider(make_chunks):
    captured: dict = {}

    async def fake_stream(payload, api_key=None):
        captured["payload"] = payload
        for chunk in make_chunks(payload):
            yield chunk

    return fake_stream, captured


def _tokens_in(payload: dict) -> list[str]:
    return TOKEN_RE.findall(json.dumps(payload, ensure_ascii=False))


def _finish(reason="tool_calls"):
    return {"choices": [{"index": 0, "delta": {}, "finish_reason": reason}]}


def _usage():
    return {"choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3}}


# ---------------- G8-a: full loop round trip ----------------

@pytest.mark.asyncio
async def test_g8a_round_trip_tool_call_arguments_deanonymized(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def make(payload):
        # provider only ever sees tokens; it echoes them inside tool arguments
        blob = json.dumps(payload["messages"], ensure_ascii=False)
        toks = TOKEN_RE.findall(blob)
        assert len(toks) >= 2
        args = json.dumps({"q": f"from:{toks[0]}", "meta": {"phone": toks[1]}, "limit": 5})
        return [
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "id": "call_ABC", "type": "function",
                 "function": {"name": "search_mcp_gmail", "arguments": ""}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"arguments": args[: len(args) // 2]}}]}, "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"arguments": args[len(args) // 2:]}}]}, "finish_reason": None}]},
            _finish(),
            _usage(),
        ]

    fake, captured = _scripted_provider(make)
    monkeypatch.setattr("gateway.routers.chat.openrouter_stream", fake)

    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, "X-LibreChat-Conversation-Id": "conv-a"},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"mail {EMAIL} then call {PHONE}"}],
            "tools": TOOLS,
            "tool_choice": "auto",
            "parallel_tool_calls": True,
            "stream": True,
        },
    )
    assert r.status_code == 200
    # 1. tool definitions forwarded byte-identical, PII never left the gateway
    assert captured["payload"]["tools"] == TOOLS
    assert captured["payload"]["tool_choice"] == "auto"
    assert captured["payload"]["parallel_tool_calls"] is True
    sent = json.dumps(captured["payload"], ensure_ascii=False)
    assert EMAIL not in sent and PHONE not in sent

    chunks = _assert_envelope_valid(r.text)
    merged = _merged_tool_calls(chunks)
    assert list(merged) == [0]
    call = merged[0]
    assert call["id"] == "call_ABC"          # INV-3
    assert call["name"] == "search_mcp_gmail"  # INV-4
    assert call["type"] == "function"
    parsed = json.loads(call["arguments"])   # INV-1: string parsing to an object
    assert parsed["q"] == f"from:{EMAIL}"
    assert parsed["meta"]["phone"] == PHONE
    assert parsed["limit"] == 5
    assert not TOKEN_RE.search(call["arguments"])
    assert chunks[-2]["choices"][0]["finish_reason"] == "tool_calls"


# ---------------- G8-b: echoed follow-up anonymized inbound ----------------

@pytest.mark.asyncio
async def test_g8b_echoed_tool_calls_and_tool_results_anonymized(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def make(payload):
        return [
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "done"}, "finish_reason": None}]},
            _finish("stop"),
            _usage(),
        ]

    fake, captured = _scripted_provider(make)
    monkeypatch.setattr("gateway.routers.chat.openrouter_stream", fake)

    follow_up = [
        {"role": "user", "content": "find my mail"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "call_ABC", "type": "function", "index": 0, "function": {
                "name": "search_mcp_gmail",
                "arguments": json.dumps({"q": f"from:{EMAIL}", "cc": [PHONE]}),
            }}]},
        {"role": "tool", "tool_call_id": "call_ABC", "name": "search_mcp_gmail",
         "content": f"1 result from {EMAIL} phone {PHONE}"},
    ]
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, "X-LibreChat-Conversation-Id": "conv-b"},
        json={"model": "direct", "messages": follow_up, "tools": TOOLS, "stream": True},
    )
    assert r.status_code == 200
    payload = captured["payload"]
    sent = json.dumps(payload, ensure_ascii=False)
    assert EMAIL not in sent and PHONE not in sent
    assert len(set(TOKEN_RE.findall(sent))) >= 2

    echoed = payload["messages"][1]
    assert echoed["content"] == ""                      # INV-11: echo content kept
    tc = echoed["tool_calls"][0]
    assert tc["id"] == "call_ABC" and tc["index"] == 0  # INV-2/3
    assert tc["function"]["name"] == "search_mcp_gmail"  # INV-4
    args = json.loads(tc["function"]["arguments"])       # INV-1
    assert TOKEN_RE.fullmatch(args["q"].removeprefix("from:"))
    assert TOKEN_RE.fullmatch(args["cc"][0])
    assert payload["messages"][2]["tool_call_id"] == "call_ABC"
    assert TOKEN_RE.search(payload["messages"][2]["content"])


# ---------------- G8-c: 25-round loop, one session ----------------

async def test_g8c_25_round_loop_tokens_stable():
    skey = session_key_for("org-1", "u_tool", "conv-loop")
    first = None
    for rnd in range(25):
        msgs = [
            {"role": "user", "content": f"round {rnd}: mail {EMAIL}"},
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": f"call_{rnd}", "type": "function", "index": 0,
                 "function": {"name": "search_mcp_gmail",
                              "arguments": json.dumps({"q": EMAIL, "phone": PHONE})}}]},
            {"role": "tool", "tool_call_id": f"call_{rnd}", "content": f"seen {PHONE}"},
        ]
        out, counts = await anonymize_messages(msgs, skey)
        blob = json.dumps(out, ensure_ascii=False)
        assert EMAIL not in blob and PHONE not in blob
        assert sum(counts.values()) >= 3
        toks = sorted(set(TOKEN_RE.findall(blob)))
        if first is None:
            first = toks
        assert toks == first  # deterministic across all 25 rounds
        args = json.loads(out[1]["tool_calls"][0]["function"]["arguments"])
        assert deanonymize_text(args["q"], skey)[0] == EMAIL
    assert len(registry().get(skey)) == 2


# ---------------- G8-d: 400k truncation, split token ----------------

async def test_g8d_truncated_tool_result_text_scan_fallback():
    skey = session_key_for("org-1", "u_tool", "conv-trunc")
    filler = "x" * 400_000
    # a token cut in half by LibreChat's 400k cap, plus intact PII after it
    content = f"{filler} <EM_ABCDEF12 {EMAIL} tail"
    truncated_args = '{"q":"' + EMAIL + '", "note": "unterminat'  # not valid JSON
    msgs = [
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "index": 0,
             "function": {"name": "n_mcp_s", "arguments": truncated_args}}]},
        {"role": "tool", "tool_call_id": "c1", "content": content},
    ]
    out, counts = await anonymize_messages(msgs, skey)
    assert counts.get("email") or counts.get("EMAIL") or sum(counts.values()) >= 2
    blob = json.dumps(out, ensure_ascii=False)
    assert EMAIL not in blob
    assert "<EM_ABCDEF12 " in out[1]["content"]  # split token left verbatim
    # fallback keeps the malformed arguments a string, PII replaced in place
    fallback_args = out[0]["tool_calls"][0]["function"]["arguments"]
    assert isinstance(fallback_args, str)
    assert fallback_args.startswith('{"q":"<') and fallback_args.endswith("unterminat")


# ---------------- G8-e: malformed arguments ----------------

async def test_g8e_malformed_arguments_text_scan_fallback():
    skey = session_key_for("org-1", "u_tool", "conv-bad")
    msgs = [{"role": "assistant", "content": "", "tool_calls": [
        {"id": "c1", "type": "function", "index": 0,
         "function": {"name": "n", "arguments": f"not json at all {EMAIL}"}}]}]
    out, counts = await anonymize_messages(msgs, skey)
    args = out[0]["tool_calls"][0]["function"]["arguments"]
    assert EMAIL not in args and TOKEN_RE.search(args)
    assert args.startswith("not json at all ")
    assert sum(counts.values()) == 1


# ---------------- Arabic + unresolved tokens ----------------

@pytest.mark.asyncio
async def test_arabic_value_round_trips_unescaped():
    skey = session_key_for("org-1", "u_tool", "conv-ar")
    arabic = f"اتصل بي على {PHONE} من فضلك"
    msgs = [{"role": "assistant", "content": "", "tool_calls": [
        {"id": "c1", "type": "function", "index": 0,
         "function": {"name": "n", "arguments": json.dumps({"note": arabic}, ensure_ascii=False)}}]}]
    out, _ = await anonymize_messages(msgs, skey)
    anon_args = out[0]["tool_calls"][0]["function"]["arguments"]
    assert PHONE not in anon_args
    assert "اتصل بي على" in anon_args and "\\u" not in anon_args

    async def resolver(text: str):
        return deanonymize_text(text, skey)

    back = await deanonymize_arguments(anon_args, resolver)
    assert json.loads(back)["note"] == arabic
    assert "\\u" not in back


@pytest.mark.asyncio
async def test_unresolved_token_in_args_stays_verbatim_and_is_counted(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    ghost = "<XX_ABCDEF123456>"

    def make(payload):
        toks = _tokens_in(payload)
        args = json.dumps({"known": toks[0], "ghost": ghost})
        return [
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "id": "c1", "type": "function",
                 "function": {"name": "n_mcp_s", "arguments": args}}]}, "finish_reason": None}]},
            _finish(),
            _usage(),
        ]

    fake, _cap = _scripted_provider(make)
    monkeypatch.setattr("gateway.routers.chat.openrouter_stream", fake)
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, "X-LibreChat-Conversation-Id": "conv-unres"},
        json={"model": "direct", "messages": [{"role": "user", "content": f"mail {EMAIL}"}],
              "tools": TOOLS, "stream": True},
    )
    assert r.status_code == 200
    chunks = _assert_envelope_valid(r.text)
    args = json.loads(_merged_tool_calls(chunks)[0]["arguments"])
    assert args["known"] == EMAIL
    assert args["ghost"] == ghost  # unresolved token left byte-identical
    outbound = [row for row in default_log().export() if row["direction"] == "outbound"]
    assert outbound and outbound[-1]["entity_counts"]["unresolved"] >= 1
    assert outbound[-1]["entity_counts"]["resolved"] >= 1


# ---------------- R4 / R5 ----------------

def test_r4_finish_tool_calls_with_no_calls_emits_no_tool_calls_key(caplog):
    t = StreamTransformer()
    with caplog.at_level("WARNING"):
        out = t.transform({"choices": [{"index": 0, "delta": {"content": "hi"}, "finish_reason": None}]})
        out += t.transform({"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]})
        out += t.finish()
    assert not any("tool_calls" in (c["choices"][0].get("delta") or {}) for c in out if c["choices"])
    assert t.drift_empty_tool_calls == 1
    assert "envelope_drift" in caplog.text


def test_r5_finish_stop_with_valid_tool_calls_preserves_them():
    t = StreamTransformer()
    out = t.transform({"choices": [{"index": 0, "delta": {"tool_calls": [
        {"index": 0, "id": "c1", "type": "function",
         "function": {"name": "a_mcp_b", "arguments": '{"x":1}'}}]}, "finish_reason": None}]})
    out += t.transform({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    out += t.finish()
    merged = _merged_tool_calls([c for c in out if c["choices"]])
    assert merged[0]["id"] == "c1" and merged[0]["name"] == "a_mcp_b"
    assert json.loads(merged[0]["arguments"]) == {"x": 1}


# ---------------- payload passthrough ----------------

def test_tools_forwarded_unchanged_and_absent_keys_omitted():
    p = build_provider_payload("direct", [], {"tools": TOOLS, "user": "u1"}, stream=False)
    assert p["tools"] == TOOLS and p["user"] == "u1"
    assert "tool_choice" not in p and "parallel_tool_calls" not in p


# ---------------- non-streaming path ----------------

@pytest.mark.asyncio
async def test_non_stream_tool_calls_deanonymized(client, monkeypatch):
    import httpx

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    captured: dict = {}

    class FakeResp:
        status_code = 200

        def __init__(self, payload):
            self._payload = payload

        def json(self):
            toks = TOKEN_RE.findall(json.dumps(self._payload, ensure_ascii=False))
            return {
                "choices": [{"index": 0, "message": {
                    "role": "assistant", "content": "",
                    "tool_calls": [{"id": "call_NS", "type": "function", "index": 0, "function": {
                        "name": "search_mcp_gmail",
                        "arguments": json.dumps({"q": toks[0]}),
                    }}]}, "finish_reason": "tool_calls"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }

    class FakeClient:
        def __init__(self, **kw):
            pass

        async def post(self, url, headers=None, json=None):
            captured["payload"] = json
            return FakeResp(json)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, "X-LibreChat-Conversation-Id": "conv-ns"},
        json={"model": "direct", "messages": [{"role": "user", "content": f"mail {EMAIL}"}],
              "tools": TOOLS, "stream": False},
    )
    assert r.status_code == 200
    body = r.json()
    msg = body["choices"][0]["message"]
    assert body["choices"][0]["finish_reason"] == "tool_calls"
    tc = msg["tool_calls"][0]
    assert tc["id"] == "call_NS" and tc["index"] == 0
    assert tc["function"]["name"] == "search_mcp_gmail"
    assert json.loads(tc["function"]["arguments"]) == {"q": EMAIL}
    assert EMAIL not in json.dumps(captured["payload"], ensure_ascii=False)

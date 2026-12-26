"""Provider-path tests. OpenRouter is mocked — no network in CI."""

import json

import httpx
import pytest

from gateway import vault as vmod
from gateway.provider import build_provider_payload, provider_to_librechat_stream


@pytest.fixture(autouse=True)
def fresh_secret():
    old = vmod._SECRET
    vmod.set_secret(b"test-secret")
    yield
    vmod.set_secret(old)


def test_payload_mapping_direct_model():
    body = {"temperature": 0.5, "max_tokens": 100, "unknown_key": "x"}
    p = build_provider_payload("direct", [{"role": "user", "content": "hi"}], body, stream=True)
    assert p["model"].startswith("stealth/") or "/" in p["model"]
    assert p["stream"] is True
    assert p["temperature"] == 0.5 and p["max_tokens"] == 100
    assert "unknown_key" not in p


def test_no_key_header_raises(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    from gateway.provider import _headers

    with pytest.raises(RuntimeError):
        _headers()


async def _gen(*chunks):
    for c in chunks:
        yield c


@pytest.mark.asyncio
async def test_stream_passthrough_resolves_tokens():
    """Provider echoes a token; resolver maps it back before yielding."""
    token = "<E_ABCDEF123456>"

    async def resolver(text: str):
        return text.replace(token, "moe@example.com"), []

    chunks = [
        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Email: "}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"content": token}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 5, "total_tokens": 8}},
    ]
    out = [c async for c in provider_to_librechat_stream(_gen(*chunks), resolver)]
    assert out[-1] == "data: [DONE]\n\n"
    joined = ""
    for s in out[:-1]:
        obj = json.loads(s.removeprefix("data: ").strip())
        if obj.get("choices") and isinstance(obj["choices"][0].get("delta", {}).get("content"), str):
            joined += obj["choices"][0]["delta"]["content"]
    assert "moe@example.com" in joined
    assert token not in joined


async def _joined_content(chunks, resolver):
    out = [c async for c in provider_to_librechat_stream(_gen(*chunks), resolver)]
    assert out[-1] == "data: [DONE]\n\n"
    joined = ""
    for s in out[:-1]:
        obj = json.loads(s.removeprefix("data: ").strip())
        if obj.get("choices") and isinstance(obj["choices"][0].get("delta", {}).get("content"), str):
            joined += obj["choices"][0]["delta"]["content"]
    return joined


def _token_resolver(token: str, value: str):
    async def resolver(text: str):
        if token in text:
            return text.replace(token, value), []
        return text, []

    return resolver


def _deltas(*texts):
    chunks = [
        {"choices": [{"index": 0, "delta": {"content": t}, "finish_reason": None}]}
        for t in texts
    ]
    chunks.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    return chunks


@pytest.mark.asyncio
async def test_token_split_across_two_deltas_resolves():
    token = "<E_ABCDEF123456>"
    resolver = _token_resolver(token, "moe@example.com")
    joined = await _joined_content(_deltas("Email: <E_ABCD", "EF123456> ok"), resolver)
    assert joined == "Email: moe@example.com ok"
    assert "<E_" not in joined


@pytest.mark.asyncio
async def test_token_split_across_three_deltas_resolves():
    token = "<E_ABCDEF123456>"
    resolver = _token_resolver(token, "moe@example.com")
    joined = await _joined_content(_deltas("Email: <E_", "ABCDEF1234", "56> ok"), resolver)
    assert joined == "Email: moe@example.com ok"


@pytest.mark.asyncio
async def test_incomplete_token_tail_is_flushed_verbatim():
    async def resolver(text: str):
        return text, []

    joined = await _joined_content(_deltas("done <AE"), resolver)
    assert joined == "done <AE"


@pytest.mark.asyncio
async def test_ordinary_angle_bracket_text_unaffected():
    async def resolver(text: str):
        return text, []

    joined = await _joined_content(_deltas("if a < b ", "and c > d then <x> ", "end"), resolver)
    assert joined == "if a < b and c > d then <x> end"


@pytest.mark.asyncio
async def test_provider_error_surfaces_as_runtime_error(monkeypatch):
    class FakeResp:
        status_code = 503

        async def aread(self):
            return b"boom"

        async def aiter_lines(self):
            return
            yield

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class FakeClient:
        def __init__(self, **kw):
            pass

        def stream(self, *a, **kw):
            return FakeResp()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    from gateway.provider import openrouter_stream

    with pytest.raises(RuntimeError, match="provider error"):
        async for _ in openrouter_stream({"model": "x", "messages": []}):
            pass


# ---- WP-4: tool-loop payload + argument de-anonymization ----

def test_payload_forwards_tool_loop_keys_byte_identical():
    tools = [{"type": "function", "function": {"name": "a.b_mcp_c", "parameters": {"type": "object"}}}]
    body = {"tools": tools, "tool_choice": {"type": "function", "function": {"name": "a.b_mcp_c"}},
            "parallel_tool_calls": False, "user": "u9"}
    p = build_provider_payload("direct", [], body, stream=True)
    assert p["tools"] is tools or p["tools"] == tools
    assert p["tools"][0]["function"]["name"] == "a.b_mcp_c"
    assert p["tool_choice"] == body["tool_choice"]
    assert p["parallel_tool_calls"] is False
    assert p["user"] == "u9"


@pytest.mark.asyncio
async def test_deanonymize_arguments_rewrites_values_only():
    from gateway.provider import deanonymize_arguments

    async def resolver(text: str):
        return text.replace("<E_ABCDEF123456>", "moe@example.com"), []

    raw = '{"<E_ABCDEF123456>":"to <E_ABCDEF123456>","n":1,"l":["<E_ABCDEF123456>"]}'
    out = await deanonymize_arguments(raw, resolver)
    parsed = json.loads(out)
    assert parsed["<E_ABCDEF123456>"] == "to moe@example.com"  # key untouched
    assert parsed["l"] == ["moe@example.com"]
    assert parsed["n"] == 1


@pytest.mark.asyncio
async def test_deanonymize_arguments_non_json_falls_back_to_text_scan():
    from gateway.provider import deanonymize_arguments

    async def resolver(text: str):
        return text.replace("<E_ABCDEF123456>", "moe@example.com"), []

    out = await deanonymize_arguments('{"q":"<E_ABCDEF123456>", trunc', resolver)
    assert out == '{"q":"moe@example.com", trunc'


@pytest.mark.asyncio
async def test_deanonymize_tool_calls_preserves_identity_fields():
    from gateway.provider import deanonymize_tool_calls

    async def resolver(text: str):
        return text.replace("<E_ABCDEF123456>", "moe@example.com"), []

    calls = [{"id": "call_x", "type": "function", "index": 0,
              "function": {"name": "x_mcp_y_mcp_z", "arguments": {"q": "<E_ABCDEF123456>"}}}]
    out = await deanonymize_tool_calls(calls, resolver)
    assert out[0]["id"] == "call_x" and out[0]["index"] == 0
    assert out[0]["function"]["name"] == "x_mcp_y_mcp_z"
    assert json.loads(out[0]["function"]["arguments"]) == {"q": "moe@example.com"}

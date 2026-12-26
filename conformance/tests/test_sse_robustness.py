import json

import pytest

from gateway.envelope import EnvelopeError, StreamTransformer, looks_like_tool_call_content


def sse_items(chunks: list[dict]) -> list[dict]:
    return chunks


async def gen(*chunks):
    for c in chunks:
        yield c


async def collect(aiter):
    return [c async for c in aiter]


@pytest.mark.asyncio
async def test_content_passthrough_shape_and_role_first():
    t = StreamTransformer()
    out = await collect(t.transform_stream(gen(
        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "Hel"}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"content": "lo"}, "finish_reason": None}]},
    )))
    assert out[0]["choices"][0]["delta"]["role"] == "assistant"
    joined = "".join(c["choices"][0]["delta"]["content"] for c in out if c["choices"] and "content" in c["choices"][0]["delta"])
    assert joined == "Hello"
    finishes = [c for c in out if c["choices"] and c["choices"][0].get("finish_reason")]
    assert len(finishes) == 1 and finishes[0]["choices"][0]["finish_reason"] == "stop"
    usage_chunks = [c for c in out if c.get("usage")]
    assert len(usage_chunks) == 1 and usage_chunks[0]["choices"] == []


@pytest.mark.asyncio
async def test_tool_calls_reemitted_as_wellformed_fragments():
    t = StreamTransformer()
    out = await collect(t.transform_stream(gen(
        {"choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "id": "call_x", "type": "function",
             "function": {"name": "search_mcp_gmail", "arguments": '{"q":'}}
        ]}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 0, "function": {"arguments": '"hi"}'}}
        ]}, "finish_reason": None}]},
    )))
    # first emitted fragment for the call must carry index+id+name (INV-6)
    first_frag = next(c["choices"][0]["delta"]["tool_calls"][0]
                      for c in out if c["choices"] and c["choices"][0]["delta"].get("tool_calls"))
    assert first_frag["index"] == 0 and first_frag["id"] == "call_x"
    assert first_frag["function"]["name"] == "search_mcp_gmail"
    # concatenated arguments across emitted fragments parse to the object (INV-1)
    args = "".join(
        c["choices"][0]["delta"]["tool_calls"][0]["function"]["arguments"]
        for c in out
        if c["choices"] and c["choices"][0]["delta"].get("tool_calls")
        and "arguments" in c["choices"][0]["delta"]["tool_calls"][0]["function"]
    )
    assert json.loads(args) == {"q": "hi"}
    finish = [c for c in out if c["choices"] and c["choices"][0].get("finish_reason")]
    assert finish[-1]["choices"][0]["finish_reason"] == "tool_calls"


@pytest.mark.asyncio
async def test_parallel_calls_order_preserved_no_cross_reorder():
    t = StreamTransformer()
    out = await collect(t.transform_stream(gen(
        {"choices": [{"index": 0, "delta": {"tool_calls": [
            {"index": 1, "id": "cb", "type": "function", "function": {"name": "nb", "arguments": "{}"}},
            {"index": 0, "id": "ca", "type": "function", "function": {"name": "na", "arguments": "{}"}},
        ]}, "finish_reason": None}]},
    )))
    emitted = [c["choices"][0]["delta"]["tool_calls"][0]
               for c in out if c["choices"] and c["choices"][0]["delta"].get("tool_calls")]
    firsts = {}
    for frag in emitted:
        firsts.setdefault(frag["index"], frag)
    assert firsts[0]["id"] == "ca" and firsts[1]["id"] == "cb"


@pytest.mark.asyncio
async def test_drops_provider_chunks_without_choices_array():
    t = StreamTransformer()
    out = await collect(t.transform_stream(gen(
        {"note": "stray keepalive"},
        {"choices": [{"index": 0, "delta": {"content": "ok"}, "finish_reason": None}]},
    )))
    assert all("choices" in c for c in out)


@pytest.mark.asyncio
async def test_non_string_content_dropped_not_forwarded():
    t = StreamTransformer()
    out = await collect(t.transform_stream(gen(
        {"choices": [{"index": 0, "delta": {"content": [{"type": "text", "text": "block"}]}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {"content": "fine"}, "finish_reason": None}]},
    )))
    contents = [c["choices"][0]["delta"]["content"] for c in out
                if c["choices"] and isinstance(c["choices"][0]["delta"].get("content"), str)]
    assert contents == ["fine"]


@pytest.mark.asyncio
async def test_usage_chunk_forwarded_and_single_finish_per_choice():
    t = StreamTransformer()
    out = await collect(t.transform_stream(gen(
        {"choices": [{"index": 0, "delta": {"content": "x"}, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
         "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}},
    )))
    finishes = [c for c in out if c["choices"] and c["choices"][0].get("finish_reason")]
    assert len(finishes) == 1  # provider finish consumed; transformer emits the single terminal
    usage = [c for c in out if c.get("usage")]
    assert usage and usage[0]["usage"]["total_tokens"] == 7


@pytest.mark.asyncio
async def test_heartbeat_passthrough_and_stall_then_graceful_abort():
    t = StreamTransformer()
    hb = {"id": "hb", "object": "chat.completion.chunk", "choices": []}
    out = await collect(t.transform_stream(gen(hb, hb)))
    # heartbeats have choices arrays -> pass through cleanly
    assert all("choices" in c for c in out)
    # simulated abort: finish() still emits terminal + usage (no hung connection)
    tail = t.finish()
    assert tail[-1].get("usage") is not None
    assert any(c["choices"] and c["choices"][0].get("finish_reason") for c in tail)


@pytest.mark.asyncio
async def test_invalid_completed_arguments_raise_envelope_error():
    t = StreamTransformer()
    with pytest.raises(EnvelopeError):
        await collect(t.transform_stream(gen(
            {"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "id": "cz", "type": "function", "function": {"name": "n", "arguments": "{oops"}}
            ]}, "finish_reason": None}]},
        )))


def test_g4_detector_flags_toolcall_shaped_content():
    assert looks_like_tool_call_content('{"name":"search_mcp_gmail","arguments":{"q":"x"}}')
    assert looks_like_tool_call_content('{"function":{"name":"n","arguments":"{}"}}')
    assert not looks_like_tool_call_content('{"just":"chat text"}')
    assert not looks_like_tool_call_content('plain answer')
    assert not looks_like_tool_call_content('{"name":"x","arguments":')

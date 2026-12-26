import json

import pytest

AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_1"}


def parse_sse(text: str) -> list[object]:
    items = []
    for block in text.split("\n\n"):
        line = block.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        if payload == "[DONE]":
            items.append("[DONE]")
        else:
            items.append(json.loads(payload))
    return items


@pytest.mark.asyncio
async def test_stream_envelope(client):
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": True,
            "stream_options": {"include_usage": True},
        },
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    items = parse_sse(r.text)
    assert items[-1] == "[DONE]"
    chunks = items[:-1]
    assert chunks, "no chunks"
    for ch in chunks:
        assert isinstance(ch, dict)
        assert "choices" in ch and isinstance(ch["choices"], list)

    first_with_delta = next(c for c in chunks if c["choices"] and c["choices"][0].get("delta"))
    assert first_with_delta["choices"][0]["delta"].get("role") == "assistant"
    contents = [
        c["choices"][0]["delta"]["content"]
        for c in chunks
        if c["choices"] and isinstance(c["choices"][0].get("delta", {}).get("content"), str)
    ]
    assert "".join(contents) == "[fusion-stub] ok"
    assert any(c["choices"] and c["choices"][0].get("finish_reason") == "stop" for c in chunks)
    usage = next(c for c in chunks if c.get("usage") is not None)
    assert usage["choices"] == []
    assert "prompt_tokens" in usage["usage"]

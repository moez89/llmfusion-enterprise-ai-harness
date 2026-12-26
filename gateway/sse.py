"""SSE helpers for the LLM Fusion gateway.

Chunk producers yield plain dicts; serialization to `data: {...}\\n\\n` strings
happens once, in the router's transform stage (gateway/routers/chat.py).
"""

import time

from .openai_shapes import completion_id


def stub_chunks(model: str, content: str) -> list[dict]:
    cid = completion_id()
    created = int(time.time())
    return [
        {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": content}, "finish_reason": None}],
        },
        {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        },
        {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "prompt_tokens_details": {"cached_tokens": 0},
                "completion_tokens_details": {"reasoning_tokens": 0},
            },
        },
    ]


async def stub_stream(model: str, content: str):
    """Async iterator of chunk dicts (NOT serialized strings) — the transformer
    consumes dicts and the router serializes once at the edge."""
    for chunk in stub_chunks(model, content):
        yield chunk


def heartbeat_chunk() -> dict:
    """LibreChat ignores chunks with an empty choices array — safe keep-alive (INV-5).

    Emitted every <=15s during long council runs so idle proxies do not kill the stream.
    """
    return {"id": "heartbeat", "object": "chat.completion.chunk", "choices": []}

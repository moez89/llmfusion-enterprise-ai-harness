"""B7/B13-lite: real provider calls behind the gateway.

`direct` spec -> OpenRouter chat completion for one model (default
stealth/ox-alpha while free; configurable). Council specs remain stubbed until
B7 full (council.py wrap). Provider key from OPENROUTER_API_KEY env — never
logged. Streaming: OpenRouter SSE chunks are passed through the B2
StreamTransformer so the LibreChat envelope contract holds regardless of what
the provider emits. De-anonymization of final text happens on the transformed
stream via a token-resolving rewriter stage.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import AsyncIterator

import httpx

from .envelope import StreamTransformer

logger = logging.getLogger("fusion.gateway")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DIRECT_MODEL = os.getenv("FUSION_DIRECT_MODEL", "stealth/ox-alpha")


def _headers() -> dict[str, str]:
    key = os.getenv("OPENROUTER_API_KEY", "")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY not configured")
    return headers_for(key)


def headers_for(key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        # attribution headers per OpenRouter docs (no secrets)
        "HTTP-Referer": "https://llmfusion.app",
        "X-Title": "LLM Fusion Gateway",
    }


async def openrouter_stream(payload: dict, api_key: str | None = None) -> AsyncIterator[dict]:
    """Yield parsed chunk dicts from OpenRouter's SSE stream.

    api_key=None -> platform pool key from env; otherwise the caller-supplied
    key (org BYOK) is used.
    """
    headers = headers_for(api_key) if api_key else _headers()
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", OPENROUTER_URL, headers=headers, json=payload) as resp:
            if resp.status_code != 200:
                body = (await resp.aread()).decode("utf-8", "replace")[:300]
                logger.error("openrouter error %s: %s", resp.status_code, body)
                raise RuntimeError(f"provider error {resp.status_code}")
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    break
                try:
                    yield json.loads(data)
                except json.JSONDecodeError:
                    logger.warning("dropping non-JSON SSE line from provider")


def build_provider_payload(model_id: str, messages: list[dict], body: dict, stream: bool) -> dict:
    """Map a gateway request to an OpenRouter payload for `direct`.

    `fusion-title` reuses the same cheap DIRECT_MODEL (the caller caps
    max_tokens and strips tools). Council-* ids never route here — they run
    through council_runner.
    """
    return {
        "model": DIRECT_MODEL,
        "messages": messages,
        "stream": stream,
        "stream_options": {"include_usage": True},
        # pass through sampling params and the tool-loop keys when present;
        # tool DEFINITIONS are app metadata, forwarded byte-identical (INV-12).
        **{
            k: body[k]
            for k in ("temperature", "max_tokens", "top_p", "tools", "tool_choice",
                      "parallel_tool_calls", "user")
            if k in body and body[k] is not None
        },
    }


# Vault tokens are `<TYPE_HEX12>`; a delta may end mid-token, so any tail that
# could still grow into a token is withheld until the next delta (F10).
TOKEN_MAX_LEN = 1 + 3 + 1 + 12 + 1  # <AAA_0123456789AB>
_PARTIAL_TOKEN_TAIL = re.compile(r"<[A-Z]{0,3}(?:_[0-9A-F]{0,12})?$")


_FULL_TOKEN_RE = re.compile(r"<[A-Z]{1,3}_[0-9A-F]{12}>")


def _content_chunk(text: str) -> dict:
    return {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}


async def _resolve(resolver, text: str) -> str:
    result = resolver(text)
    if hasattr(result, "__await__"):
        result = await result
    resolved, _unres = result
    return resolved


async def deanonymize_arguments(raw: str, resolver) -> str:
    """Resolve vault tokens in every string VALUE of a tool-call arguments
    string. Token-lookup based, never offset-based; keys, structure and
    non-string types are untouched (INV-1/11). Non-JSON arguments (truncated or
    malformed) fall back to a plain text scan."""
    if not isinstance(raw, str) or not raw or not _FULL_TOKEN_RE.search(raw):
        return raw
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return await _resolve(resolver, raw)
    if not isinstance(parsed, (dict, list)):
        return await _resolve(resolver, raw)

    async def walk(node):
        if isinstance(node, str):
            return await _resolve(resolver, node) if _FULL_TOKEN_RE.search(node) else node
        if isinstance(node, dict):
            return {k: await walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [await walk(v) for v in node]
        return node

    return json.dumps(await walk(parsed), separators=(",", ":"), ensure_ascii=False)


async def deanonymize_tool_calls(tool_calls: list, resolver) -> list:
    """Non-streaming counterpart: rewrite argument VALUES on a complete message's
    tool_calls. `id`, `type`, `index` and `function.name` pass through untouched."""
    out = []
    for tc in tool_calls or []:
        fn = tc.get("function") if isinstance(tc, dict) else None
        if not isinstance(fn, dict):
            out.append(tc)
            continue
        args = fn.get("arguments")
        if isinstance(args, (dict, list)):  # R2 shape from a non-streaming provider
            args = json.dumps(args, separators=(",", ":"), ensure_ascii=False)
        if not isinstance(args, str):
            out.append(tc)
            continue
        out.append({**tc, "function": {**fn, "arguments": await deanonymize_arguments(args, resolver)}})
    return out


async def resolve_tool_call_args(chunks: AsyncIterator[dict], resolver) -> AsyncIterator[dict]:
    """De-anonymize tool-call arguments on the OUTGOING chunk stream.

    The StreamTransformer buffers every fragment and re-emits each call as one
    opener chunk plus one chunk carrying the fully assembled arguments, so the
    rewrite always sees complete JSON and no tokenized fragment is ever emitted.
    """
    async for ch in chunks:
        for choice in (ch.get("choices") if isinstance(ch, dict) else None) or []:
            tcs = ((choice or {}).get("delta") or {}).get("tool_calls")
            for tc in tcs or []:
                fn = tc.get("function") if isinstance(tc, dict) else None
                if isinstance(fn, dict) and isinstance(fn.get("arguments"), str):
                    fn["arguments"] = await deanonymize_arguments(fn["arguments"], resolver)
        yield ch


async def provider_to_librechat_stream(
    provider_stream: AsyncIterator[dict],
    resolver,
) -> AsyncIterator[str]:
    """Transform provider chunks -> SSE strings with de-anonymization applied
    to content deltas. `resolver(token_text) -> (text, unresolved)` is the
    pipeline deanonymizer bound to the session."""
    transformer = StreamTransformer()

    async def resolve_contents(chunks: AsyncIterator[dict]) -> AsyncIterator[dict]:
        held = ""

        async def _resolve_text(text: str) -> str:
            return await _resolve(resolver, text)

        async for ch in chunks:
            choices = ch.get("choices") if isinstance(ch, dict) else None
            terminal = False
            if isinstance(choices, list):
                for c in choices:
                    if (c or {}).get("finish_reason") is not None:
                        terminal = True
                    delta = (c or {}).get("delta") or {}
                    content = delta.get("content")
                    if isinstance(content, str):
                        resolved = await _resolve_text(held + content)
                        held = ""
                        if not terminal:
                            m = _PARTIAL_TOKEN_TAIL.search(resolved)
                            if m and len(resolved) - m.start() <= TOKEN_MAX_LEN:
                                held = resolved[m.start():]
                                resolved = resolved[: m.start()]
                        delta["content"] = resolved
            if terminal and held:
                yield _content_chunk(held)
                held = ""
            yield ch
        if held:
            yield _content_chunk(held)

    outgoing = resolve_tool_call_args(
        transformer.transform_stream(resolve_contents(provider_stream)), resolver
    )
    async for out in outgoing:
        if isinstance(out, str):
            yield out
        else:
            yield f"data: {json.dumps(out, separators=(',', ':'), ensure_ascii=False)}\n\n"
    yield "data: [DONE]\n\n"

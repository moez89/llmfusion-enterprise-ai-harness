import logging
import os

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from ..audit import default_log
from ..auth import AuthContext, resolve_org
from ..config import SPEC_MODEL_IDS, ttl_for_spec
from ..council_runner import council_events, council_result_chunks
from ..envelope import EnvelopeError, StreamTransformer, looks_like_tool_call_content
from ..errors import GatewayError
from ..identity import parse_identity
from ..openai_shapes import non_stream_completion
from ..persist import (
    _TOKEN_RE,
    anonymize_messages_p,
    audit_append_p,
    deanonymize_text_p,
    persist_enabled,
    usage_record_p,
)
from ..persist import _ensure as _ensure_persist
from ..pipeline import anonymize_messages, deanonymize_text, ensure_sweeper, session_key_for
from ..provider import (
    OPENROUTER_URL,
    deanonymize_tool_calls,
    headers_for,
    build_provider_payload,
    openrouter_stream,
    provider_to_librechat_stream,
)
from ..org_store import OrgStore
from ..sse import stub_stream

logger = logging.getLogger("fusion.gateway")

router = APIRouter(prefix="/v1", tags=["chat"])

STUB = "[fusion-stub] ok"


def _parse_sse_usage(line: str) -> dict | None:
    """Return the usage object of an SSE data line, or None. Content deltas that
    merely mention the word "usage" are not usage chunks (F13)."""
    if not line.startswith("data:"):
        return None
    payload = line[len("data:"):].strip()
    if not payload or payload == "[DONE]":
        return None
    import json as _json

    try:
        chunk = _json.loads(payload)
    except (ValueError, TypeError):
        return None
    if not isinstance(chunk, dict):
        return None
    usage = chunk.get("usage")
    return usage if isinstance(usage, dict) and usage else None


async def _with_usage_metering(sse_stream, org_id, user_id, model):
    """Pass SSE strings through; record the LAST usage chunk of the stream for
    PAYG attribution. Metering must never break the stream."""
    last_usage: dict | None = None
    async for s in sse_stream:
        usage = _parse_sse_usage(s)
        if usage is not None:
            last_usage = usage
        yield s
    if last_usage is not None and persist_enabled():
        try:
            await usage_record_p(
                org_id=org_id, user_id=user_id, model=model,
                prompt_tokens=last_usage.get("prompt_tokens", 0),
                completion_tokens=last_usage.get("completion_tokens", 0),
            )
        except Exception:
            logger.exception("usage metering failed — stream already delivered")


DRIFT_COUNTS = {"toolcall_shaped_content": 0, "empty_tool_calls": 0}


async def _g4_detector(provider_stream, saw_tools: bool = True):
    """Wrap a provider chunk stream; record drift when tool-call-shaped JSON
    appears in content while the request carried tools, or when the provider
    finishes with `tool_calls` yet emitted none (G4 / R4)."""
    saw_calls = False
    async for chunk in provider_stream:
        choices = chunk.get("choices") if isinstance(chunk, dict) else None
        if isinstance(choices, list):
            for ch in choices:
                delta = (ch or {}).get("delta") or {}
                if delta.get("tool_calls"):
                    saw_calls = True
                content = delta.get("content")
                if saw_tools and isinstance(content, str) and looks_like_tool_call_content(content):
                    DRIFT_COUNTS["toolcall_shaped_content"] += 1
                    logger.warning(
                        "toolcall_shaped_content detected with tools present "
                        "(#7639 drift — council member likely misconfigured); count=%d",
                        DRIFT_COUNTS["toolcall_shaped_content"],
                    )
                if (ch or {}).get("finish_reason") == "tool_calls" and not saw_calls:
                    DRIFT_COUNTS["empty_tool_calls"] += 1
                    logger.warning(
                        "envelope_drift: provider finish_reason=tool_calls with no tool_call "
                        "deltas (#14435 class); count=%d",
                        DRIFT_COUNTS["empty_tool_calls"],
                    )
        yield chunk


def _sse(obj: dict) -> str:
    import json as _json

    return f"data: {_json.dumps(obj, separators=(',', ':'), ensure_ascii=False)}\n\n"


MALFORMED_APOLOGY = "The upstream response was malformed and could not be delivered safely."
PROVIDER_APOLOGY = (
    "Sorry — an error occurred while the provider was generating this response, "
    "so it ended early. Please try again."
)


def _terminal_error_sse(message: str) -> list[str]:
    """Graceful mid-stream termination: apologetic delta, finish_reason, zeroed
    usage, [DONE]. No internal details ever reach the client (F8)."""
    return [
        _sse({"choices": [{"index": 0, "delta": {"content": message}, "finish_reason": None}]}),
        _sse({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}),
        _sse({
            "choices": [],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "prompt_tokens_details": {"cached_tokens": 0},
                "completion_tokens_details": {"reasoning_tokens": 0},
            },
        }),
        "data: [DONE]\n\n",
    ]


async def _transform(provider_stream, had_tools: bool = False):
    """Transform stage between provider bytes and LibreChat SSE.

    Yields SSE strings. Today wraps the stub stream (identity behavior).
    B7/B13 replace the inner stream with real provider/council output; the
    transformer contract holds.
    """
    import json as _json

    transformer = StreamTransformer()
    source = _g4_detector(provider_stream, True) if had_tools else provider_stream
    try:
        async for chunk in transformer.transform_stream(source):
            if isinstance(chunk, str):
                yield chunk
            else:
                yield _sse(chunk)
        yield "data: [DONE]\n\n"
    except EnvelopeError:
        # fail gracefully mid-stream per spec §8: apologetic terminal chunk, not a hang
        for s in _terminal_error_sse(MALFORMED_APOLOGY):
            yield s


@router.post("/chat/completions")
async def chat_completions(request: Request, auth: AuthContext = Depends(resolve_org)):
    body = await request.json()
    ident = parse_identity(dict(request.headers))
    # X-LibreChat-Org-Id is advisory metadata only — the bearer key decides the org.
    org_id = auth.org_id
    if ident.org_id and ident.org_id != org_id:
        logger.info("ignoring asserted org %r — key authenticates %r", ident.org_id, org_id)
    user_id = ident.user_id or (body.get("user") or None)
    if not user_id:
        raise GatewayError(401, "Missing user identity", "auth_error", "unauthorized")

    model = body.get("model")
    if model not in SPEC_MODEL_IDS:
        raise GatewayError(404, f"Model {model!r} not found", "invalid_request_error", "model_not_found")

    skey = session_key_for(org_id, user_id, ident.conversation_id)
    ttl_seconds = ttl_for_spec(model)
    ensure_sweeper()

    # --- live anonymization (fail-closed): durable store if configured ---
    messages = body.get("messages") or []
    try:
        if persist_enabled():
            messages, entity_counts = await anonymize_messages_p(messages, skey, ttl_seconds)
        else:
            messages, entity_counts = await anonymize_messages(messages, skey, ttl_seconds)
        pii_count = sum(entity_counts.values())
    except Exception:
        logger.exception("anonymization failed — refusing request (fail-closed)")
        raise GatewayError(503, "anonymization engine unavailable", "server_error", "anonymizer_down")

    async def _audit(direction: str, counts: dict[str, int]) -> None:
        if persist_enabled():
            await audit_append_p(
                user_id=user_id,
                org_id=org_id,
                conversation_id=ident.conversation_id,
                message_id=ident.message_id,
                model=model,
                direction=direction,
                entity_counts=counts,
                vault_session_id=skey,
            )
        else:
            default_log().append(
                user_id=user_id,
                org_id=org_id,
                conversation_id=ident.conversation_id,
                message_id=ident.message_id,
                model=model,
                direction=direction,
                entity_counts=counts,
                vault_session_id=skey,
            )

    try:
        await _audit("inbound", entity_counts)
    except Exception:
        logger.exception("audit write failed — refusing request (fail-closed)")
        raise GatewayError(503, "audit writer unavailable", "server_error", "audit_down")

    # Outbound accounting: how many tokens were de-anonymized on the way back.
    out_counts = {"resolved": 0, "unresolved": 0}

    async def _deanonymize(text: str):
        if persist_enabled():
            resolved, unres = await deanonymize_text_p(text, skey)
        else:
            resolved, unres = deanonymize_text(text, skey)
        seen = len(_TOKEN_RE.findall(text or ""))
        out_counts["unresolved"] += len(unres)
        out_counts["resolved"] += max(0, seen - len(unres))
        return resolved, unres

    async def _audit_outbound() -> None:
        """Fail-closed like the inbound row — callers on an already-streamed
        response use _audit_outbound_safe instead."""
        try:
            await _audit("outbound", dict(out_counts))
        except Exception:
            logger.exception("outbound audit write failed — refusing response (fail-closed)")
            raise GatewayError(503, "audit writer unavailable", "server_error", "audit_down")

    async def _audit_outbound_safe() -> None:
        try:
            await _audit_outbound()
        except Exception:
            logger.exception("outbound audit write failed after response was streamed")

    async def _finalize_stream(inner, apology: str):
        """Guard a live SSE generator: on a mid-stream failure emit graceful
        terminal chunks (F8), then record the outbound audit row (F16)."""
        try:
            async for s in inner:
                yield s
        except Exception:
            logger.exception("stream failed mid-flight — emitting graceful terminal chunks")
            for s in _terminal_error_sse(apology):
                yield s
        await _audit_outbound_safe()

    stream = bool(body.get("stream"))
    platform_key = os.getenv("OPENROUTER_API_KEY", "")

    # --- per-org BYOK resolution (org comes from the authenticated key) ---
    byok_key = None
    if persist_enabled():
        try:
            vault = await _ensure_persist()
            if vault is not None:
                store = OrgStore(vault.engine)
                byok_key = await store.byok_key_for(org_id)
        except Exception:
            logger.exception("org BYOK lookup failed — falling back to pool key")
            byok_key = None
    effective_key = byok_key or platform_key

    # `fusion-title` is a real (tiny) completion whenever a key exists — otherwise
    # LibreChat conversation titles read "[fusion-stub] ok" (F21). Keyless
    # deployments and the conformance suite keep the stub.
    is_title = model == "fusion-title"
    use_provider = model in ("direct", "fusion-title") and effective_key != ""
    TITLE_MAX_TOKENS = 32

    if model.startswith("council-"):
        try:
            async def _council_sse():
                text = ""
                usage = {}
                async for kind, payload in council_events(model, messages, api_key=effective_key):
                    if kind == "heartbeat":
                        yield _sse(payload)
                    else:
                        text, usage = payload
                resolved, _unres = await _deanonymize(text)
                for chunk in council_result_chunks(model, resolved, usage):
                    yield _sse(chunk)
                yield "data: [DONE]\n\n"

            if stream:
                return StreamingResponse(
                    _finalize_stream(_council_sse(), PROVIDER_APOLOGY),
                    media_type="text/event-stream",
                )
            text, usage = None, {}
            async for kind, payload in council_events(
                model, messages, heartbeat_s=3600, api_key=effective_key,
            ):
                if kind == "result":
                    text, usage = payload
            resolved, _unres = await _deanonymize(text or "")
            completion = non_stream_completion(model, resolved)
            completion["usage"] = usage
            await _audit_outbound()
            return completion
        except RuntimeError as exc:
            logger.error("council failure: %s", exc)
            raise GatewayError(502, str(exc), "server_error", "council_error")

    if use_provider:
        try:
            payload = build_provider_payload(model, messages, body, stream)
            had_tools = bool(body.get("tools")) and not is_title
            if is_title:
                # Titles: cheapest possible shape — the `direct` model, a hard
                # token cap, no tools. LibreChat asks non-streamed; a streamed
                # title still works through the shared path below.
                payload["max_tokens"] = TITLE_MAX_TOKENS
                payload.pop("tools", None)
                payload.pop("tool_choice", None)
                payload.pop("parallel_tool_calls", None)
            if stream:
                async def resolver(text: str):
                    return await _deanonymize(text)

                provider_chunks = openrouter_stream(payload, effective_key)
                if had_tools:
                    provider_chunks = _g4_detector(provider_chunks, True)
                return StreamingResponse(
                    _finalize_stream(
                        _with_usage_metering(
                            provider_to_librechat_stream(provider_chunks, resolver),
                            org_id, user_id, model,
                        ),
                        PROVIDER_APOLOGY,
                    ),
                    media_type="text/event-stream",
                )
            # non-streaming: request non-stream from provider
            payload["stream"] = False
            payload.pop("stream_options", None)
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(OPENROUTER_URL, headers=headers_for(effective_key), json=payload)
            if resp.status_code != 200:
                logger.error("openrouter error %s: %s", resp.status_code, resp.text[:300])
                raise GatewayError(502, "provider error", "server_error", "provider_error")
            data = resp.json()
            provider_msg = (data.get("choices") or [{}])[0].get("message") or {}
            content = provider_msg.get("content", "")
            resolved, _unres = await _deanonymize(content or "")
            out_tool_calls = None
            raw_calls = provider_msg.get("tool_calls")
            if isinstance(raw_calls, list) and raw_calls:
                async def _resolver(text: str):
                    return await _deanonymize(text)

                out_tool_calls = await deanonymize_tool_calls(raw_calls, _resolver)
            usage = data.get("usage") or {}
            if persist_enabled():
                await usage_record_p(
                    org_id=org_id, user_id=user_id, model=model,
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                )
            completion = non_stream_completion(model, resolved, tool_calls=out_tool_calls)
            completion["usage"] = {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
                "prompt_tokens_details": {"cached_tokens": 0},
                "completion_tokens_details": {"reasoning_tokens": 0},
            }
            await _audit_outbound()
            return completion
        except GatewayError:
            raise
        except RuntimeError as exc:
            logger.error("provider failure: %s", exc)
            raise GatewayError(502, str(exc), "server_error", "provider_error")

    # --- stub path (council-* specs until B7 full) ---
    stub_text = STUB
    if pii_count:
        stub_text = f"{STUB} (scanned: {pii_count} sensitive value(s) tokenized)"

    try:
        if stream:
            return StreamingResponse(
                _finalize_stream(
                    _transform(stub_stream(model, stub_text), bool(body.get("tools"))),
                    MALFORMED_APOLOGY,
                ),
                media_type="text/event-stream",
            )
        completion = non_stream_completion(model, stub_text)
        content, _unresolved = await _deanonymize(completion["choices"][0]["message"]["content"])
        completion["choices"][0]["message"]["content"] = content
        await _audit_outbound()
        return completion
    except EnvelopeError as exc:
        raise GatewayError(502, f"upstream produced a malformed envelope: {exc}", "server_error", "bad_envelope")
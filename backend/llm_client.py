"""Provider-agnostic LLM client.

Public API: query_model, query_models_parallel, query_models_as_completed,
query_model_stream. Each call resolves the canonical model id
(e.g. "openai/gpt-5.1") to a ProviderRoute via config.MODEL_PROVIDER_OVERRIDES
(falling back to OpenRouter) and dispatches to one of two backends based on
provider.kind:

    "openai_compat"    — httpx POST to provider.api_base, OpenAI shape.
                         Used for OpenRouter (default), OpenAI, Google (via
                         its OpenAI-compat endpoint), and xAI.
    "anthropic_native" — official `anthropic` SDK, Messages API shape.
                         Used for direct Anthropic. Translates inbound
                         OpenAI-shape messages (role=system extraction,
                         image_url → image-block conversion) to the
                         Messages API.

Stage A wired only OpenRouter. Stage B added OpenAI/Google/xAI direct. Stage
B.1 (this file) adds Anthropic via the official SDK.
"""

import asyncio
import json
import os
import random
import time
import httpx
from typing import AsyncIterator, Awaitable, Callable, List, Dict, Any, Optional, Tuple

from .config import (
    DEFAULT_LLM_PROVIDER,
    LLMProvider,
    MAX_PROVIDERS_PER_MODEL,
    MIN_PROVIDERS_PER_MODEL,
    MODEL_FALLBACK_ROUTES,
    MODEL_PROVIDER_OVERRIDES,
    ProviderRoute,
)
from .call_context import get_api_key_override, get_call_context

# Strong references to in-flight telemetry-write tasks. Without this, asyncio
# only weakly references the dispatched coroutines and the GC can cancel them
# mid-write under load — losing the very metrics we're trying to collect.
_telemetry_tasks: set = set()


def _truncate(s: Optional[str], n: int = 2000) -> Optional[str]:
    if s is None:
        return None
    s = str(s)
    return s if len(s) <= n else s[:n - 3] + "..."


async def _record_call(
    *,
    model_slug: str,
    route: ProviderRoute,
    status: str,
    latency_ms: int,
    ttft_ms: Optional[int] = None,
    error: Optional[BaseException] = None,
    usage: Optional[Dict[str, Any]] = None,
    cost_usd: Optional[float] = None,
) -> None:
    """Best-effort telemetry write — one ModelCallLog row per LLM call.

    Wrapped in `asyncio.create_task` by the caller so it never blocks the
    request. Catches and swallows every exception: telemetry must never
    take down a user-facing flow."""
    try:
        from .database import AsyncSessionLocal
        from .models.model_call_log import ModelCallLog
        ctx = get_call_context()
        usage = usage or {}
        row = ModelCallLog(
            user_id=ctx.get("user_id"),
            conversation_id=ctx.get("conversation_id"),
            message_id=ctx.get("message_id"),
            stage=ctx.get("stage"),
            model_slug=model_slug,
            outbound_model_id=_outbound_model_id(model_slug, route),
            provider_name=route.provider.name,
            status=status,
            error_class=(type(error).__name__ if error is not None else None),
            error_message=(_truncate(repr(error)) if error is not None else None),
            latency_ms=latency_ms,
            ttft_ms=ttft_ms,
            # OpenAI-shape and Anthropic-shape token fields land where they fit.
            prompt_tokens=usage.get("prompt_tokens") or usage.get("input_tokens"),
            completion_tokens=usage.get("completion_tokens") or usage.get("output_tokens"),
            prompt_cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens")
                if isinstance(usage.get("prompt_tokens_details"), dict)
                else usage.get("cached_tokens"),
            cache_read_input_tokens=usage.get("cache_read_input_tokens"),
            cache_creation_input_tokens=usage.get("cache_creation_input_tokens"),
            cost_usd=cost_usd,
        )
        async with AsyncSessionLocal() as session:
            session.add(row)
            await session.commit()
    except Exception as e:
        # Last-resort guard — never raise out of telemetry.
        print(f"telemetry write failed for {model_slug}: {e}")


def _capture_llm_exception(exc: BaseException, *, model: str, provider: str, kind: str) -> None:
    """Surface a provider call failure to Sentry, tagged so we can group by
    chairman/member model. Provider exceptions used to disappear into a
    print()+return-None pattern; without this, chairman timeouts / 4xx /
    5xx / SDK validation errors stay invisible in the dashboard and we
    can't tell why the chairman flow hangs."""
    try:
        import sentry_sdk
        with sentry_sdk.push_scope() as scope:
            scope.set_tag("llm_model", model)
            scope.set_tag("llm_provider", provider)
            scope.set_tag("llm_kind", kind)
            sentry_sdk.capture_exception(exc)
    except Exception:
        pass


def _dispatch_telemetry(**kwargs) -> None:
    """Fire-and-forget the telemetry write. Strong-refs the task so the GC
    can't cancel it mid-execution under load."""
    try:
        task = asyncio.create_task(_record_call(**kwargs))
        _telemetry_tasks.add(task)
        task.add_done_callback(_telemetry_tasks.discard)
    except RuntimeError:
        # No running event loop (e.g. called from a sync test) — skip silently.
        pass

# Default max_tokens for the Anthropic backend (the SDK requires it but our
# callers don't pass one). 16K covers any council/code-review reply we've
# seen; streams use a larger cap because timeouts aren't a concern there.
_ANTHROPIC_MAX_TOKENS_DEFAULT = 16000
_ANTHROPIC_MAX_TOKENS_STREAM = 64000


# ---------------------------------------------------------------------------
# Transient-error retry
# ---------------------------------------------------------------------------
# A provider call fails for one of two very different reasons. A 400/404/422
# means the request itself is wrong (retired slug, bad payload) — retrying
# just burns latency and money, and the route-chain fallback can't help
# either. A 429 / 5xx / timeout / connection-reset is *transient*: the same
# request usually succeeds a moment later. We retry only the latter, with
# exponential backoff + jitter (honoring Retry-After when the provider sends
# it), *before* falling through to the next route in resolve_route_chain.
# This is what turns the dashboard's HTTPStatusError bursts (rate limits,
# provider blips) into silent recoveries instead of user-visible failures.
_RETRYABLE_STATUS = frozenset({408, 429, 500, 502, 503, 504})
_MAX_ATTEMPTS = 3            # initial try + up to 2 retries, per route
_MAX_TIMEOUT_RETRIES = 1     # each timeout burns a full per-call timeout — cap tight
_BASE_BACKOFF_S = 0.5
_MAX_BACKOFF_S = 8.0

# Per-provider 429 circuit: after a direct provider exhausts retries on 429,
# skip it for 60s and fall through to the next route. OpenRouter is never
# skipped — it's the backstop. Process-local; a restart resets the cool-off.
_CIRCUIT_COOL_OFF_S = 60.0
_open_until: dict[str, float] = {}


def reset_circuits() -> None:
    """Drop every open circuit. Tests only."""
    _open_until.clear()


def trip_circuit(provider_name: str, now: Optional[float] = None) -> None:
    """Open the circuit for `provider_name`. OpenRouter is a no-op."""
    if provider_name == DEFAULT_LLM_PROVIDER.name:
        return
    _open_until[provider_name] = (now if now is not None else time.monotonic()) + _CIRCUIT_COOL_OFF_S


def circuit_is_open(provider_name: str, now: Optional[float] = None) -> bool:
    until = _open_until.get(provider_name)
    if until is None:
        return False
    t = now if now is not None else time.monotonic()
    if t >= until:
        _open_until.pop(provider_name, None)
        return False
    return True


def _is_429(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429
    status = getattr(exc, "status_code", None)
    return status == 429


def _maybe_trip_circuit(provider_name: str, exc: BaseException, now: Optional[float] = None) -> None:
    if _is_429(exc):
        trip_circuit(provider_name, now=now)


class ProviderBadResponse(Exception):
    """Provider returned a 2xx but a non-JSON / unparseable body.

    Seen from OpenRouter under load (rare HTML error page returned with 200)
    and, occasionally, from direct providers behind Cloudflare. Treated as
    transient so `_retry_transient` retries and the route chain still falls
    through to the next provider if the same one keeps returning garbage.
    """


def _is_timeout_error(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TimeoutException):
        return True
    # Anthropic SDK raises its own APITimeoutError; match by class name so we
    # don't have to import the SDK here (it's a lazy/optional dependency).
    return type(exc).__name__ == "APITimeoutError"


def _is_retryable_error(exc: BaseException) -> bool:
    if _is_timeout_error(exc):
        return True
    # Bad/non-JSON provider bodies are transient (see ProviderBadResponse).
    if isinstance(exc, ProviderBadResponse):
        return True
    # httpx transport-level errors (DNS, connection reset, broken pipe) are
    # transient. HTTPStatusError is a sibling, not a subclass, so it's checked
    # separately below.
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in _RETRYABLE_STATUS
    # Anthropic SDK status errors (and any other httpx-derived client) expose
    # .status_code; reuse the same retryable set.
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status in _RETRYABLE_STATUS
    # Anthropic connection errors carry no status code — match by name.
    return type(exc).__name__ == "APIConnectionError"


def _retry_after_seconds(exc: BaseException) -> Optional[float]:
    """Honor a provider's Retry-After header (delta-seconds form) on 429/503.
    The HTTP-date form is ignored — we fall back to computed backoff."""
    resp = getattr(exc, "response", None)
    headers = getattr(resp, "headers", None)
    if not headers:
        return None
    val = headers.get("retry-after") or headers.get("Retry-After")
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _backoff_delay(attempt_index: int, exc: BaseException) -> float:
    after = _retry_after_seconds(exc)
    if after is not None:
        return max(0.0, min(after, _MAX_BACKOFF_S))
    capped = min(_BASE_BACKOFF_S * (2 ** attempt_index), _MAX_BACKOFF_S)
    # Equal jitter (half fixed, half random) so parallel council members all
    # hitting the same provider don't retry in lockstep and re-collide.
    return capped * 0.5 + random.random() * capped * 0.5


async def _retry_transient(
    attempt: Callable[[], Awaitable[Any]],
    *,
    model: str,
    provider_name: str,
) -> Any:
    """Run `attempt()`, retrying it on transient failures. Non-retryable
    errors — and the final attempt's error — propagate to the caller
    unchanged, so existing per-call telemetry/fallback behavior is preserved.

    `attempt` MUST be safe to re-run: for streaming, the caller only raises
    here when zero tokens were emitted, so a retry never re-delivers text the
    user already saw."""
    timeouts_used = 0
    last_exc: Optional[BaseException] = None
    for n in range(_MAX_ATTEMPTS):
        try:
            return await attempt()
        except Exception as e:  # noqa: BLE001 — re-raised below unless retryable
            last_exc = e
            if not _is_retryable_error(e) or n + 1 >= _MAX_ATTEMPTS:
                _maybe_trip_circuit(provider_name, e)
                raise
            if _is_timeout_error(e):
                timeouts_used += 1
                if timeouts_used > _MAX_TIMEOUT_RETRIES:
                    _maybe_trip_circuit(provider_name, e)
                    raise
            delay = _backoff_delay(n, e)
            print(
                f"Transient error from {model} via {provider_name} "
                f"(attempt {n + 1}/{_MAX_ATTEMPTS}): {e!r} — retrying in "
                f"{delay:.1f}s"
            )
            await asyncio.sleep(delay)
    # The loop only exits via return or raise; this keeps type-checkers happy.
    assert last_exc is not None
    raise last_exc


def resolve_route(model: str) -> ProviderRoute:
    """Look up the routing override for a model, falling back to OpenRouter."""
    override = MODEL_PROVIDER_OVERRIDES.get(model)
    if override is not None:
        return override
    return ProviderRoute(provider=DEFAULT_LLM_PROVIDER)


def _route_has_key(route: ProviderRoute) -> bool:
    """True if the route's provider has a non-empty API key in the environment.

    A direct/fallback route whose key env var is unset must be skipped: the
    auth header would be built as ``Authorization: Bearer `` (empty), which
    h11 rejects outright (``LocalProtocolError: Illegal header value``) or the
    provider answers 401 — either way it's a wasted round-trip that's also
    logged as a failure before the chain falls through. Skipping keyless
    routes keeps the "Recent LLM Call Failures" view clean and shaves the dead
    latency. The OpenRouter backstop is exempt (see resolve_route_chain)."""
    key_env = route.provider.api_key_env
    return bool(key_env and os.getenv(key_env, "").strip())


def resolve_route_chain(model: str) -> List[ProviderRoute]:
    """Ordered route chain: primary → per-model fallback routes → OpenRouter.

    1. Primary: the direct-provider override from MODEL_PROVIDER_OVERRIDES.
    2. Fallbacks: intermediate routes from MODEL_FALLBACK_ROUTES — typically
       an alternative fast-inference provider that beats OpenRouter on
       latency/cost (e.g. Fireworks primary → Alibaba DashScope → OR).
    3. OpenRouter: universal backstop. Every council slug is a valid OR slug.

    Deduplication: if a route's provider already appears earlier in the
    chain it's skipped — no point retrying the same vendor twice.

    Keyless-route skipping: direct/fallback routes whose provider API key is
    unset are omitted (see _route_has_key) so we never emit a malformed empty
    Bearer header or pay for a doomed round-trip. The OpenRouter backstop is
    always appended regardless, so a call still resolves even when every
    direct key is missing.

    Open 429 circuit: a direct/fallback provider that recently exhausted
    retries on 429 is skipped for `_CIRCUIT_COOL_OFF_S` (60s). OpenRouter
    is never skipped.

    BYOK: when a caller-supplied key is in force (call_context.api_key_override)
    the chain collapses to the OpenRouter backstop — that key is an OpenRouter
    key, and routing part of the run through platform-funded direct providers
    would silently bill the wrong account."""
    if get_api_key_override():
        return [ProviderRoute(provider=DEFAULT_LLM_PROVIDER)]
    chain: List[ProviderRoute] = []
    seen_providers: set = set()
    primary = MODEL_PROVIDER_OVERRIDES.get(model)
    if (
        primary is not None
        and _route_has_key(primary)
        and not circuit_is_open(primary.provider.name)
    ):
        chain.append(primary)
        seen_providers.add(primary.provider.name)
    for fallback in MODEL_FALLBACK_ROUTES.get(model, []):
        if (
            fallback.provider.name not in seen_providers
            and _route_has_key(fallback)
            and not circuit_is_open(fallback.provider.name)
        ):
            chain.append(fallback)
            seen_providers.add(fallback.provider.name)
    if DEFAULT_LLM_PROVIDER.name not in seen_providers:
        chain.append(ProviderRoute(provider=DEFAULT_LLM_PROVIDER))
    return chain


def validate_provider_coverage() -> List[str]:
    """Check that every model in MODEL_PROVIDER_OVERRIDES has between
    MIN_PROVIDERS_PER_MODEL and MAX_PROVIDERS_PER_MODEL providers in its
    full route chain. Returns a list of warning strings (empty = all OK).
    Called by the weekly catalog check and can be wired into app startup."""
    warnings = []
    for model in MODEL_PROVIDER_OVERRIDES:
        chain = resolve_route_chain(model)
        n = len(chain)
        if n < MIN_PROVIDERS_PER_MODEL:
            warnings.append(
                f"{model}: only {n} provider(s) in chain "
                f"(minimum {MIN_PROVIDERS_PER_MODEL}). "
                f"Chain: {[r.provider.name for r in chain]}"
            )
        elif n > MAX_PROVIDERS_PER_MODEL:
            warnings.append(
                f"{model}: {n} providers in chain "
                f"(maximum {MAX_PROVIDERS_PER_MODEL}). "
                f"Chain: {[r.provider.name for r in chain]}"
            )
    return warnings


def resolve_provider(model: str) -> LLMProvider:
    return resolve_route(model).provider


def _outbound_model_id(model: str, route: ProviderRoute) -> str:
    if route.outbound_id:
        return route.outbound_id
    if route.provider.strip_provider_prefix and "/" in model:
        return model.split("/", 1)[1]
    return model


def _auth_headers(provider: LLMProvider) -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {_api_key_for(provider)}",
        "Content-Type": "application/json",
    }


def _api_key_for(provider: LLMProvider) -> str:
    """The key to authenticate `provider` with.

    A BYOK override (call_context.api_key_override) is an OpenRouter key, so it
    only replaces the OpenRouter pool key; every other provider keeps its own
    platform credential. With no override in force this is the pre-existing
    env-var read, unchanged."""
    override = get_api_key_override()
    if override and provider.name == DEFAULT_LLM_PROVIDER.name:
        return override
    return os.getenv(provider.api_key_env, "")


def _compute_cost(route: ProviderRoute, usage: Dict[str, Any]) -> float:
    """Cost in USD. Prefers `usage.cost` (OpenRouter convention); falls back
    to token-counts × per-1M pricing on the route. When Anthropic prompt
    caching is enabled, this separates cache reads (0.10× input price) and
    cache writes (1.25× input price for the default 5-min ephemeral TTL)
    from uncached input — otherwise we'd over-bill on cache hits."""
    if usage.get("cost") is not None:
        return float(usage.get("cost") or 0.0)
    # Uncached input — OpenRouter/OpenAI shape uses prompt_tokens,
    # Anthropic shape uses input_tokens; both arrive here normalized.
    prompt = int(
        usage.get("prompt_tokens") or usage.get("input_tokens") or 0
    )
    completion = int(
        usage.get("completion_tokens") or usage.get("output_tokens") or 0
    )
    # Anthropic-only — zero for other providers and when caching is off.
    cache_read = int(usage.get("cache_read_input_tokens") or 0)
    cache_create = int(usage.get("cache_creation_input_tokens") or 0)
    if prompt == 0 and completion == 0 and cache_read == 0 and cache_create == 0:
        return 0.0
    in_price = route.input_price_per_1m_usd
    out_price = route.output_price_per_1m_usd
    return (
        prompt * in_price
        + cache_read * (in_price * 0.10)
        + cache_create * (in_price * 1.25)
        + completion * out_price
    ) / 1_000_000.0


# ---------------------------------------------------------------------------
# Anthropic translation helpers
# ---------------------------------------------------------------------------

def _to_anthropic_messages(
    messages: List[Dict[str, Any]],
) -> Tuple[Optional[str], List[Dict[str, Any]]]:
    """Convert OpenAI-style messages to Anthropic's Messages API shape.

    Returns (system_str, messages_list):
      - Concatenates any `role: "system"` messages into the top-level system
        prompt (Anthropic forbids them inline).
      - Converts `image_url` content blocks (data: URLs or http(s) URLs)
        into Anthropic `image` blocks with the right source variant.
      - Leaves string content untouched.
    """
    system_parts: List[str] = []
    out: List[Dict[str, Any]] = []
    for msg in messages:
        role = msg.get("role")
        content = msg.get("content")
        if role == "system":
            if isinstance(content, str):
                system_parts.append(content)
            continue
        if role not in ("user", "assistant"):
            continue
        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue
        new_blocks: List[Dict[str, Any]] = []
        for block in content or []:
            btype = block.get("type")
            if btype == "text":
                new_blocks.append({"type": "text", "text": block.get("text", "")})
            elif btype == "image_url":
                url = (block.get("image_url") or {}).get("url", "")
                if url.startswith("data:"):
                    header, _, data = url.partition(",")
                    media = header.removeprefix("data:").split(";")[0]
                    new_blocks.append({
                        "type": "image",
                        "source": {"type": "base64", "media_type": media, "data": data},
                    })
                elif url:
                    new_blocks.append({
                        "type": "image",
                        "source": {"type": "url", "url": url},
                    })
            # Unknown block types are dropped — they'd 400 on Anthropic anyway.
        out.append({"role": role, "content": new_blocks})
    system_str = "\n\n".join(system_parts) if system_parts else None
    return system_str, out


def _anthropic_extract_text(content_blocks: Any) -> str:
    """Pull the concatenated text from a Message's .content list."""
    parts: List[str] = []
    for block in content_blocks or []:
        if getattr(block, "type", None) == "text":
            parts.append(getattr(block, "text", "") or "")
    return "".join(parts)


# Anthropic's output_config.format.schema is stricter than the OpenAI-compat
# json_schema shape — it 400s on validation keywords the OpenAI/Google
# providers accept silently. Strip them recursively before dispatch so a
# schema authored for the general case (e.g. CLARIFY_SCHEMA's maxItems: 3)
# doesn't crash the Claude chairman flow. Prompts still describe the intent.
_ANTHROPIC_UNSUPPORTED_SCHEMA_KEYS = frozenset({
    "maxItems", "minItems", "maxLength", "minLength",
    "maximum", "minimum", "exclusiveMaximum", "exclusiveMinimum",
    "pattern", "format", "multipleOf", "uniqueItems",
})


def _sanitize_schema_for_anthropic(node: Any) -> Any:
    if isinstance(node, dict):
        return {
            k: _sanitize_schema_for_anthropic(v)
            for k, v in node.items()
            if k not in _ANTHROPIC_UNSUPPORTED_SCHEMA_KEYS
        }
    if isinstance(node, list):
        return [_sanitize_schema_for_anthropic(item) for item in node]
    return node


def _anthropic_usage_dict(usage: Any) -> Dict[str, Any]:
    """Pull token counts off the SDK's Usage object. Keeps the three input
    classes separate so _compute_cost can bill each at its correct rate:
        input_tokens                  → 1.0× input price (uncached)
        cache_read_input_tokens       → 0.10× input price (90% discount)
        cache_creation_input_tokens   → 1.25× input price (5-min ephemeral TTL)
        output_tokens                 → 1.0× output price
    """
    if usage is None:
        return {}
    return {
        "input_tokens": getattr(usage, "input_tokens", 0) or 0,
        "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
        "output_tokens": getattr(usage, "output_tokens", 0) or 0,
    }


# ---------------------------------------------------------------------------
# Backend: OpenAI-compatible (OpenRouter, OpenAI, Google, xAI)
# ---------------------------------------------------------------------------

async def _openai_compat_query(
    model: str,
    route: ProviderRoute,
    messages: List[Dict[str, Any]],
    timeout: float,
    reasoning_effort: Optional[str],
    output_schema: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    # Some providers (Together for Qwen 3.6 Plus) return 400 on non-streaming
    # for specific models. Reuse the streaming path to collect the response
    # into the non-streaming shape — no on_delta, so it behaves like a
    # synchronous call from the caller's perspective.
    if route.requires_streaming:
        return await _openai_compat_stream(
            model, route, messages, on_delta=None,
            timeout=timeout, reasoning_effort=reasoning_effort,
            output_schema=output_schema,
        )
    provider = route.provider
    payload: Dict[str, Any] = {
        "model": _outbound_model_id(model, route),
        "messages": messages,
    }
    if provider.accepts_usage_include:
        # OpenRouter convention — returns usage.cost in the response body.
        # Other providers either ignore or 400 on this field; we fall back
        # to token-based cost computation via the route's per-1M pricing.
        payload["usage"] = {"include": True}
    if route.max_tokens_default is not None:
        payload["max_tokens"] = route.max_tokens_default
    if reasoning_effort and provider.supports_reasoning_effort:
        # Suppressed when the provider's OpenAI-compat layer 400s on the
        # field (e.g. google_direct). The fallback route — OpenRouter —
        # still honors reasoning_effort via OR's native translation, so
        # the dial isn't lost; it just doesn't go through the direct hop.
        payload["reasoning"] = {"effort": reasoning_effort}
    if route.extra_payload:
        # Provider-specific flags (e.g. Alibaba's enable_thinking: false).
        payload.update(route.extra_payload)
    if output_schema is not None:
        # OpenAI's structured-output shape — Google Gemini, OpenAI, xAI all
        # accept this. Providers that don't support it return 400 on the
        # response_format field; caller's None-return path covers that.
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "structured_response",
                "schema": output_schema,
                "strict": True,
            },
        }

    async def _attempt() -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                provider.api_base,
                headers=_auth_headers(provider),
                json=payload,
            )
            response.raise_for_status()
            try:
                return response.json()
            except ValueError as e:
                raise ProviderBadResponse(
                    f"non-JSON 2xx body from {provider.name}: {e}"
                ) from e

    start = time.monotonic()
    try:
        data = await _retry_transient(_attempt, model=model, provider_name=provider.name)
        message = data["choices"][0]["message"]
        usage = data.get("usage", {}) or {}
        cost = _compute_cost(route, usage)
        latency_ms = int((time.monotonic() - start) * 1000)
        _dispatch_telemetry(
            model_slug=model, route=route, status="success",
            latency_ms=latency_ms, ttft_ms=latency_ms,
            usage=usage, cost_usd=cost,
        )
        return {
            "content": message.get("content"),
            "reasoning_details": message.get("reasoning_details"),
            "cost": cost,
        }
    except Exception as e:
        latency_ms = int((time.monotonic() - start) * 1000)
        _dispatch_telemetry(
            model_slug=model, route=route, status="failed",
            latency_ms=latency_ms, error=e,
        )
        _capture_llm_exception(e, model=model, provider=provider.name, kind="openai_compat")
        print(f"Error querying model {model} via {provider.name}: {e}")
        return None


async def _openai_compat_stream(
    model: str,
    route: ProviderRoute,
    messages: List[Dict[str, Any]],
    on_delta: Optional[Callable[[str], Awaitable[None]]],
    timeout: float,
    reasoning_effort: Optional[str],
    output_schema: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    provider = route.provider
    payload: Dict[str, Any] = {
        "model": _outbound_model_id(model, route),
        "messages": messages,
        "stream": True,
    }
    if provider.accepts_usage_include:
        payload["usage"] = {"include": True}
    if route.max_tokens_default is not None:
        payload["max_tokens"] = route.max_tokens_default
    if reasoning_effort and provider.supports_reasoning_effort:
        # Suppressed when the provider's OpenAI-compat layer 400s on the
        # field (e.g. google_direct). The fallback route — OpenRouter —
        # still honors reasoning_effort via OR's native translation, so
        # the dial isn't lost; it just doesn't go through the direct hop.
        payload["reasoning"] = {"effort": reasoning_effort}
    if route.extra_payload:
        payload.update(route.extra_payload)
    if output_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "structured_response",
                "schema": output_schema,
                "strict": True,
            },
        }

    overall_start = time.monotonic()

    async def _attempt() -> Dict[str, Any]:
        parts: List[str] = []
        last_usage: Dict[str, Any] = {}
        start = time.monotonic()
        first_token_at: Optional[float] = None
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream(
                    "POST",
                    provider.api_base,
                    headers=_auth_headers(provider),
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line or not line.startswith("data:"):
                            # OpenRouter sends ": OPENROUTER PROCESSING" keep-alives.
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                        except ValueError:
                            continue
                        choices = chunk.get("choices") or []
                        if choices:
                            piece = (choices[0].get("delta") or {}).get("content")
                            if piece:
                                if first_token_at is None:
                                    first_token_at = time.monotonic()
                                parts.append(piece)
                                if on_delta is not None:
                                    await on_delta(piece)
                        usage = chunk.get("usage")
                        if usage:
                            last_usage = usage
            cost = _compute_cost(route, last_usage)
            latency_ms = int((time.monotonic() - start) * 1000)
            ttft_ms = int((first_token_at - start) * 1000) if first_token_at else latency_ms
            _dispatch_telemetry(
                model_slug=model, route=route, status="success",
                latency_ms=latency_ms, ttft_ms=ttft_ms,
                usage=last_usage, cost_usd=cost,
            )
            return {"content": "".join(parts), "reasoning_details": None, "cost": cost}
        except Exception as e:
            # Stream broke mid-flight. If we already emitted tokens, return them
            # as a partial-success and DON'T propagate — retrying would re-send
            # text the user has already seen. Only a zero-content failure is
            # raised, so _retry_transient can safely re-attempt from scratch.
            if parts:
                cost = _compute_cost(route, last_usage)
                latency_ms = int((time.monotonic() - start) * 1000)
                ttft_ms = int((first_token_at - start) * 1000) if first_token_at else None
                _dispatch_telemetry(
                    model_slug=model, route=route, status="success",
                    latency_ms=latency_ms, ttft_ms=ttft_ms,
                    usage=last_usage, cost_usd=cost,
                )
                print(f"Stream of model {model} via {provider.name} ended early: {e}")
                return {"content": "".join(parts), "reasoning_details": None, "cost": cost}
            raise

    try:
        return await _retry_transient(_attempt, model=model, provider_name=provider.name)
    except Exception as e:
        latency_ms = int((time.monotonic() - overall_start) * 1000)
        _dispatch_telemetry(
            model_slug=model, route=route, status="failed",
            latency_ms=latency_ms, ttft_ms=None, error=e,
        )
        _capture_llm_exception(e, model=model, provider=provider.name, kind="openai_compat_stream")
        print(f"Error streaming model {model} via {provider.name}: {e}")
        return None


# ---------------------------------------------------------------------------
# Backend: Anthropic native (official SDK)
# ---------------------------------------------------------------------------

# Lazy import — keeps the module importable in tests/CI without the SDK
# installed. Real callers hit the SDK only when a Claude model is routed
# here via MODEL_PROVIDER_OVERRIDES.
_anthropic_client = None
_AsyncAnthropic = None


def _get_anthropic_client():
    global _anthropic_client, _AsyncAnthropic
    if _anthropic_client is None:
        from anthropic import AsyncAnthropic  # type: ignore
        _AsyncAnthropic = AsyncAnthropic
        # AsyncAnthropic reads ANTHROPIC_API_KEY from env by default.
        _anthropic_client = AsyncAnthropic()
    return _anthropic_client


async def _anthropic_query(
    model: str,
    route: ProviderRoute,
    messages: List[Dict[str, Any]],
    timeout: float,
    reasoning_effort: Optional[str],
    output_schema: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    provider = route.provider
    start = time.monotonic()
    try:
        client = _get_anthropic_client()
        system_str, anth_messages = _to_anthropic_messages(messages)
        kwargs: Dict[str, Any] = {
            "model": _outbound_model_id(model, route),
            "max_tokens": _ANTHROPIC_MAX_TOKENS_DEFAULT,
            "messages": anth_messages,
            "timeout": timeout,
        }
        if system_str is not None:
            kwargs["system"] = system_str
        if output_schema is not None:
            existing = kwargs.get("output_config", {}) or {}
            kwargs["output_config"] = {
                **existing,
                "format": {
                    "type": "json_schema",
                    "schema": _sanitize_schema_for_anthropic(output_schema),
                },
            }
        if reasoning_effort and route.supports_effort:
            kwargs["output_config"] = {
                **(kwargs.get("output_config") or {}),
                "effort": reasoning_effort,
            }
        if route.enable_prompt_caching:
            kwargs["cache_control"] = {"type": "ephemeral"}

        async def _attempt():
            return await client.messages.create(**kwargs)

        response = await _retry_transient(_attempt, model=model, provider_name=provider.name)
        usage = _anthropic_usage_dict(response.usage)
        cost = _compute_cost(route, usage)
        latency_ms = int((time.monotonic() - start) * 1000)
        _dispatch_telemetry(
            model_slug=model, route=route, status="success",
            latency_ms=latency_ms, ttft_ms=latency_ms,
            usage=usage, cost_usd=cost,
        )
        return {
            "content": _anthropic_extract_text(response.content),
            "reasoning_details": None,
            "cost": cost,
        }
    except Exception as e:
        latency_ms = int((time.monotonic() - start) * 1000)
        _dispatch_telemetry(
            model_slug=model, route=route, status="failed",
            latency_ms=latency_ms, error=e,
        )
        _capture_llm_exception(e, model=model, provider=provider.name, kind="anthropic_native")
        print(f"Error querying model {model} via {provider.name}: {e}")
        return None


async def _anthropic_stream(
    model: str,
    route: ProviderRoute,
    messages: List[Dict[str, Any]],
    on_delta: Optional[Callable[[str], Awaitable[None]]],
    timeout: float,
    reasoning_effort: Optional[str],
    output_schema: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    provider = route.provider
    overall_start = time.monotonic()

    async def _attempt() -> Dict[str, Any]:
        parts: List[str] = []
        start = time.monotonic()
        first_token_at: Optional[float] = None
        try:
            client = _get_anthropic_client()
            system_str, anth_messages = _to_anthropic_messages(messages)
            kwargs: Dict[str, Any] = {
                "model": _outbound_model_id(model, route),
                "max_tokens": _ANTHROPIC_MAX_TOKENS_STREAM,
                "messages": anth_messages,
                "timeout": timeout,
            }
            if system_str is not None:
                kwargs["system"] = system_str
            if output_schema is not None:
                existing = kwargs.get("output_config", {}) or {}
                kwargs["output_config"] = {
                    **existing,
                    "format": {
                        "type": "json_schema",
                        "schema": _sanitize_schema_for_anthropic(output_schema),
                    },
                }
            if reasoning_effort and route.supports_effort:
                kwargs["output_config"] = {
                    **(kwargs.get("output_config") or {}),
                    "effort": reasoning_effort,
                }
            if route.enable_prompt_caching:
                kwargs["cache_control"] = {"type": "ephemeral"}
            async with client.messages.stream(**kwargs) as stream:
                async for piece in stream.text_stream:
                    if piece:
                        if first_token_at is None:
                            first_token_at = time.monotonic()
                        parts.append(piece)
                        if on_delta is not None:
                            await on_delta(piece)
                final = await stream.get_final_message()
            usage = _anthropic_usage_dict(final.usage)
            cost = _compute_cost(route, usage)
            latency_ms = int((time.monotonic() - start) * 1000)
            ttft_ms = int((first_token_at - start) * 1000) if first_token_at else latency_ms
            _dispatch_telemetry(
                model_slug=model, route=route, status="success",
                latency_ms=latency_ms, ttft_ms=ttft_ms,
                usage=usage, cost_usd=cost,
            )
            return {
                "content": "".join(parts),
                "reasoning_details": None,
                "cost": cost,
            }
        except Exception as e:
            # Partial-success: if tokens were already streamed, keep them and
            # DON'T propagate (retrying would re-send seen text). Only a
            # zero-content failure is raised, so _retry_transient can safely
            # re-attempt. cost=0.0 since the SDK never delivered final usage.
            if parts:
                latency_ms = int((time.monotonic() - start) * 1000)
                ttft_ms = int((first_token_at - start) * 1000) if first_token_at else None
                _dispatch_telemetry(
                    model_slug=model, route=route, status="success",
                    latency_ms=latency_ms, ttft_ms=ttft_ms,
                    usage={}, cost_usd=0.0,
                )
                print(f"Stream of model {model} via {provider.name} ended early: {e}")
                return {"content": "".join(parts), "reasoning_details": None, "cost": 0.0}
            raise

    try:
        return await _retry_transient(_attempt, model=model, provider_name=provider.name)
    except Exception as e:
        latency_ms = int((time.monotonic() - overall_start) * 1000)
        _dispatch_telemetry(
            model_slug=model, route=route, status="failed",
            latency_ms=latency_ms, ttft_ms=None, error=e,
        )
        _capture_llm_exception(e, model=model, provider=provider.name, kind="anthropic_native_stream")
        print(f"Error streaming model {model} via {provider.name}: {e}")
        return None


# ---------------------------------------------------------------------------
# Public API — dispatches to the right backend
# ---------------------------------------------------------------------------

async def query_model(
    model: str,
    messages: List[Dict[str, str]],
    timeout: float = 120.0,
    reasoning_effort: Optional[str] = None,
    output_schema: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Query a single model. Returns {'content', 'reasoning_details', 'cost'}
    or None on failure. `reasoning_effort` ("low"|"medium"|"high") drives the
    effort dial — OpenAI-compat backends forward it as `reasoning.effort`;
    the Anthropic backend forwards it as `output_config.effort` (and skips
    it for models that don't support effort, e.g. Sonnet 4.5 / Haiku 4.5).

    `output_schema` (JSON Schema dict) opts the call into structured output:
    Anthropic via `output_config.format.json_schema`; OpenAI-compat via
    `response_format: {type: "json_schema", json_schema: {...}}`. Providers
    that don't support strict schemas may return free-form JSON or 400;
    callers should be prepared to parse + validate the returned `content`."""
    for i, route in enumerate(resolve_route_chain(model)):
        if route.provider.kind == "anthropic_native":
            result = await _anthropic_query(model, route, messages, timeout, reasoning_effort, output_schema)
        else:
            result = await _openai_compat_query(model, route, messages, timeout, reasoning_effort, output_schema)
        if result is not None:
            if i > 0:
                result["fallback_used"] = route.provider.name
                print(f"Fallback engaged for {model}: served by {route.provider.name}")
            return result
    return None


async def query_models_parallel(
    models: List[str],
    messages: List[Dict[str, str]],
    reasoning_effort: Optional[str] = None,
) -> Dict[str, Optional[Dict[str, Any]]]:
    """Fan out to multiple models in parallel; block until all finish."""
    tasks = [query_model(m, messages, reasoning_effort=reasoning_effort) for m in models]
    responses = await asyncio.gather(*tasks)
    return {m: r for m, r in zip(models, responses)}


async def query_models_as_completed(
    models: List[str],
    messages: List[Dict[str, str]],
) -> AsyncIterator[Tuple[str, Optional[Dict[str, Any]]]]:
    """Yield (model, response) as each finishes — drives per-model progress
    events so the UI can reveal each council member's answer as it lands."""
    async def _run(m: str):
        return m, await query_model(m, messages)

    tasks = [asyncio.create_task(_run(m)) for m in models]
    for coro in asyncio.as_completed(tasks):
        model, response = await coro
        yield model, response


async def query_model_stream(
    model: str,
    messages: List[Dict[str, Any]],
    on_delta: Optional[Callable[[str], Awaitable[None]]] = None,
    timeout: float = 120.0,
    reasoning_effort: Optional[str] = None,
    output_schema: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Token-streaming query. Calls `on_delta(piece)` per content chunk;
    returns the same shape as query_model. On stream error, returns whatever
    was accumulated (or None if nothing was) — graceful degradation."""
    # Stream fallback is safe because the backends only return None on a
    # *hard* failure with zero content emitted — partial-success paths keep
    # whatever was streamed and return it as-is. So on_delta never sees
    # duplicate text across retries.
    for i, route in enumerate(resolve_route_chain(model)):
        if route.provider.kind == "anthropic_native":
            result = await _anthropic_stream(model, route, messages, on_delta, timeout, reasoning_effort, output_schema)
        else:
            result = await _openai_compat_stream(model, route, messages, on_delta, timeout, reasoning_effort, output_schema)
        if result is not None:
            if i > 0:
                result["fallback_used"] = route.provider.name
                print(f"Stream fallback engaged for {model}: served by {route.provider.name}")
            return result
    return None

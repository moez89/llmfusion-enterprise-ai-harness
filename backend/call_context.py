"""Per-call telemetry context — contextvars that propagate user/conversation/
message/stage identity down through the LLM client without API churn.

Set at the boundary (FastAPI endpoint, council orchestrator, support
handler) and read inside `llm_client._record_call` when the row is
written. `contextvars` propagate cleanly through `asyncio.gather` /
`as_completed` so each fan-out task gets its own snapshot — a child task
setting `stage='stage2'` doesn't leak into a sibling still on 'stage1'.

Use the `model_call_context(...)` context manager at the call site to
set whatever fields are known; nested `with` blocks layer naturally
(e.g. outer block sets user_id/conversation_id; council functions set
stage as they cycle through stage1 → stage2 → stage3).
"""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional

# Each field is its own ContextVar so callers can layer overrides without
# bundling everything into a single dict.
_user_id_var: ContextVar[Optional[str]] = ContextVar("call_user_id", default=None)
_conversation_id_var: ContextVar[Optional[str]] = ContextVar("call_conversation_id", default=None)
_message_id_var: ContextVar[Optional[str]] = ContextVar("call_message_id", default=None)
_stage_var: ContextVar[Optional[str]] = ContextVar("call_stage", default=None)
# BYOK: an OpenRouter key that replaces the platform pool key for the duration
# of a block. Set by the Fusion gateway when the calling org supplies its own
# key; unset (None) everywhere in the consumer product, which keeps reading
# OPENROUTER_API_KEY from the environment exactly as before.
_api_key_var: ContextVar[Optional[str]] = ContextVar("call_api_key", default=None)


def get_call_context() -> dict:
    """Snapshot the current telemetry context. Returns a dict the row writer
    can splat onto ModelCallLog kwargs. All values may be None."""
    return {
        "user_id": _user_id_var.get(),
        "conversation_id": _conversation_id_var.get(),
        "message_id": _message_id_var.get(),
        "stage": _stage_var.get(),
    }


def get_api_key_override() -> Optional[str]:
    """The caller-supplied provider key in force, or None for the platform key."""
    return _api_key_var.get()


@contextmanager
def api_key_override(api_key: Optional[str]) -> Iterator[None]:
    """Route LLM calls made inside the block through `api_key` (BYOK).

    A falsy key is a no-op, so callers can pass whatever they resolved without
    branching. Applies to OpenRouter-routed calls only — see
    llm_client.resolve_route_chain / _auth_headers."""
    if not api_key:
        yield
        return
    token = _api_key_var.set(api_key)
    try:
        yield
    finally:
        _api_key_var.reset(token)


@contextmanager
def model_call_context(
    *,
    user_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    message_id: Optional[str] = None,
    stage: Optional[str] = None,
) -> Iterator[None]:
    """Set any subset of the telemetry context for the duration of the block.

    Unset (None) arguments leave the corresponding var unchanged — so an
    outer block can set user_id/conversation_id once and inner blocks can
    add/replace just `stage` for each pipeline step."""
    tokens = []
    if user_id is not None:
        tokens.append((_user_id_var, _user_id_var.set(user_id)))
    if conversation_id is not None:
        tokens.append((_conversation_id_var, _conversation_id_var.set(conversation_id)))
    if message_id is not None:
        tokens.append((_message_id_var, _message_id_var.set(message_id)))
    if stage is not None:
        tokens.append((_stage_var, _stage_var.set(stage)))
    try:
        yield
    finally:
        # Reset in reverse order so layered contexts unwind cleanly.
        for var, token in reversed(tokens):
            var.reset(token)

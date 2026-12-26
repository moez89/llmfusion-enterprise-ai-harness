"""B7-full: wrap backend.council.run_full_council behind council-* specs.

Anonymize-once / de-anonymize-once is the caller's job (pipeline already
tokenized inbound messages). This module only:
- maps spec -> member list (quick=2, balanced=4, full=all)
- renders the conversation into the single question string the council
  engine accepts (WP-5 / F14a — prior turns used to be dropped silently)
- runs the proven council engine, optionally against an org BYOK key
- returns chairman synthesis text + a coarse usage dict
"""

from __future__ import annotations

import asyncio
import logging
import os

from backend.call_context import api_key_override
from backend.config import CHAIRMAN_MODEL, COUNCIL_MODELS
from backend.council import run_full_council

from .sse import heartbeat_chunk, stub_chunks

logger = logging.getLogger("fusion.gateway")

TIER_SIZES = {
    "council-quick": 2,
    "council-balanced": 4,
    "council-full": None,  # all members
}


def models_for_spec(spec: str) -> list[str]:
    members = [m for m in COUNCIL_MODELS if m != CHAIRMAN_MODEL]
    n = TIER_SIZES.get(spec)
    if n is None:
        return members
    return members[:n]


def message_text(content) -> str:
    """Flatten an OpenAI-shape message content to plain text.

    Strings pass through; multimodal part lists keep their text parts only
    (images are not forwarded to the council engine on this path)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            p.get("text", "")
            for p in content
            if isinstance(p, dict) and p.get("type") == "text"
        ]
        return "\n".join(t for t in parts if t)
    return ""


def last_user_text(messages: list[dict]) -> str:
    for msg in reversed(messages):
        if msg.get("role") == "user":
            text = message_text(msg.get("content"))
            if text:
                return text
    return ""


def build_council_query(messages: list[dict]) -> str:
    """Render the conversation as the single question string the council
    engine takes (F14a).

    `run_full_council` accepts a `user_query: str` only — there is no history
    parameter anywhere in its call tree — so multi-turn context is preserved
    as an explicit transcript preamble prepended to the final user turn.
    Single-turn requests produce exactly the bare question, so existing
    behavior is unchanged.

    System turns are omitted: they are client instructions, not conversation
    history, and the council engine builds its own stage prompts. Messages
    are already anonymized by the caller — nothing is re-tokenized here.
    """
    last_index = None
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].get("role") == "user" and message_text(messages[i].get("content")):
            last_index = i
            break
    if last_index is None:
        return ""
    question = message_text(messages[last_index].get("content"))
    turns: list[str] = []
    for msg in messages[:last_index]:
        role = msg.get("role")
        if role not in ("user", "assistant"):
            continue
        text = message_text(msg.get("content"))
        if not text:
            continue
        turns.append(f"{'User' if role == 'user' else 'Assistant'}: {text}")
    if not turns:
        return question
    transcript = "\n\n".join(turns)
    return (
        "The conversation so far, for context:\n\n"
        "--- BEGIN CONVERSATION HISTORY ---\n"
        f"{transcript}\n"
        "--- END CONVERSATION HISTORY ---\n\n"
        "Current question:\n"
        f"{question}"
    )


async def run_council_spec(
    spec: str, messages: list[dict], api_key: str | None = None,
) -> tuple[str, dict]:
    """Returns (chairman_text, usage). Raises RuntimeError if every member fails.

    `api_key` is the caller's effective provider key. When it differs from the
    platform pool key (i.e. the org supplied BYOK) it is installed for the
    duration of the run via `backend.call_context.api_key_override`, which the
    llm_client honors for OpenRouter-routed calls. Passing the platform key —
    or nothing — is a no-op, so the consumer product is untouched.
    """
    query = build_council_query(messages)
    if not query:
        raise RuntimeError("no user message to send to council")
    members = models_for_spec(spec)
    logger.info("council %s starting with %d members", spec, len(members))
    override = api_key if api_key and api_key != os.getenv("OPENROUTER_API_KEY", "") else None
    with api_key_override(override):
        _s1, _s2, stage3, metadata = await run_full_council(
            query, council_models=members, chairman_model=CHAIRMAN_MODEL,
        )
    text = (stage3 or {}).get("response") or ""
    if not text or text.startswith("Error:") or text.startswith("All models failed"):
        raise RuntimeError("council produced no synthesis")
    # Cost stays internal (popped inside run_full_council). Usage tokens unknown
    # without provider-side accounting — emit zeros rather than invent numbers.
    usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "prompt_tokens_details": {"cached_tokens": 0},
        "completion_tokens_details": {"reasoning_tokens": 0},
    }
    _ = metadata  # reserved for B8 stage traces
    return text, usage


async def council_events(
    spec: str,
    messages: list[dict],
    heartbeat_s: float = 15.0,
    api_key: str | None = None,
):
    """Yield ('heartbeat', chunk) while the council runs, then ('result', (text, usage))."""
    task = asyncio.create_task(run_council_spec(spec, messages, api_key=api_key))
    while not task.done():
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=heartbeat_s)
        except asyncio.TimeoutError:
            yield "heartbeat", heartbeat_chunk()
    yield "result", task.result()


def council_result_chunks(spec: str, text: str, usage: dict) -> list[dict]:
    chunks = stub_chunks(spec, text)
    chunks[-1]["usage"] = usage
    return chunks

"""Live-path anonymization pipeline (B7 pre-wiring).

Connects detector -> vault -> text for the /v1/chat/completions request path:
- Inbound: every user/tool message's string content is scanned; detected PII
  is replaced with deterministic tokens before the stub/provider stage sees it.
- Outbound: assistant content has tokens resolved back to values.
- Fail-closed: if the session/vault layer raises, the request is refused
  (spec §8) — never forward unscanned text.

Session key = user_id + conversation id (falls back to request-scoped when
conversation id absent, e.g. title calls).
"""

from __future__ import annotations

import asyncio
import logging

from .detector import detect
from .msgscan import transform_message
from .ner import detect_ner_map, ner_enabled
from .vault import SessionRegistry, Tokenizer, TTL_QUICK

logger = logging.getLogger("fusion.gateway")

_registry = SessionRegistry(default_ttl=TTL_QUICK)


def session_key_for(org_id: str | None, user_id: str, conversation_id: str | None) -> str:
    # Partition by org to prevent cross-tenant collisions when users share IDs across orgs.
    # If org_id is missing (shouldn't happen in production), fall back to "unknown" prefix.
    org_prefix = org_id or "unknown"
    conv_part = conversation_id or "_adhoc_"
    return f"{org_prefix}|{user_id}|{conv_part}"


def registry() -> SessionRegistry:
    return _registry


async def anonymize_messages(
    messages: list[dict], session_key: str, ttl_seconds: int = TTL_QUICK
) -> tuple[list[dict], dict[str, int]]:
    """Tokenize PII in user/tool message content. Returns (new_messages, counts_by_type).

    system messages are passed through untouched (instructions, not user data).
    Non-string content (image blocks) passes through structurally intact.

    Async because the NER layer is an HTTP call to the sidecar: scanned texts
    are collected first, sent concurrently, then replacement runs synchronously.
    """
    sess = _registry.get(session_key, ttl_seconds)
    tz = Tokenizer(sess)
    counts: dict[str, int] = {}

    scanned: list[str] = []
    if ner_enabled():
        for msg in messages:
            transform_message(msg, lambda t: (scanned.append(t), t)[1])
    ner_by_text = await detect_ner_map(scanned)

    def _anon(text: str) -> str:
        detections = detect(text) + ner_by_text.get(text, [])
        if not detections:
            return text
        for d in detections:
            counts[d.entity_type] = counts.get(d.entity_type, 0) + 1
        return tz.anonymize_text(text, [(d.entity_type, d.value) for d in detections])

    out = [transform_message(msg, _anon) for msg in messages]
    return out, counts


def deanonymize_text(text: str, session_key: str) -> tuple[str, list[str]]:
    sess = _registry.get(session_key)
    tz = Tokenizer(sess)
    return tz.deanonymize_text(text)


# --- TTL sweeper (F11) --------------------------------------------------------
# Expired vault entries must not linger past their TTL even when nobody touches
# them again. Started lazily from the chat router so it works standalone AND
# when the gateway is mounted inside the consumer app.

SWEEP_INTERVAL_S = 60
_sweeper_started = False
_sweeper_task: asyncio.Task | None = None
_sweeper_loop = None


async def sweep_once() -> dict[str, int]:
    """One sweep iteration over the in-memory registry and, when configured,
    the persistent vault. Never raises."""
    result = {"memory": 0, "persistent": 0}
    try:
        result["memory"] = _registry.sweep_expired()
    except Exception:
        logger.exception("in-memory vault sweep failed")
    try:
        from .persist import _ensure as _ensure_persist
        from .persist import persist_enabled

        if persist_enabled():
            vault = await _ensure_persist()
            result["persistent"] = await vault.sweep_expired()
    except Exception:
        logger.exception("persistent vault sweep failed")
    return result


async def sweep_loop(interval_s: int = SWEEP_INTERVAL_S) -> None:
    while True:
        try:
            await asyncio.sleep(interval_s)
            await sweep_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("vault sweeper iteration failed — continuing")


def ensure_sweeper() -> None:
    """Idempotently start the sweeper on the running loop (restarts if the loop
    it was bound to went away)."""
    global _sweeper_started, _sweeper_task, _sweeper_loop
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.debug("no running loop — sweeper not started")
        return
    if _sweeper_started and _sweeper_loop is loop and not _sweeper_task.done():
        return
    _sweeper_task = asyncio.ensure_future(sweep_loop())
    _sweeper_loop = loop
    _sweeper_started = True


def stop_sweeper() -> None:
    """Test helper — cancel and reset the sweeper."""
    global _sweeper_started, _sweeper_task, _sweeper_loop
    if _sweeper_task is not None:
        _sweeper_task.cancel()
    _sweeper_task = None
    _sweeper_loop = None
    _sweeper_started = False

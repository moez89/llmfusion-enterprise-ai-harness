"""Envelope transformer primitives for the LLM Fusion gateway.

Implements the LibreChat wire contract from planning/02-gateway-interface-spec.md:
buffer streamed tool-call fragments by index, normalize adversarial provider
shapes (#14435 class), rewrite argument VALUES only (INV-1/4/12), and re-emit a
well-formed SSE stream (INV-5..10). Value rewriting is injected so the B6 vault
plugs in later without touching this module.
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass

logger = logging.getLogger("fusion.gateway")


class EnvelopeError(Exception):
    """Unrecoverable provider envelope shape — never emit a half-envelope."""


@dataclass(frozen=True)
class CompletedToolCall:
    index: int
    id: str
    name: str
    arguments: str  # concatenated fragments; must json.loads to an object


class ToolCallBuffer:
    """Merges streamed tool-call fragments keyed by `index` (INV-2, INV-10)."""

    def __init__(self) -> None:
        self._order: list[int] = []
        self._calls: dict[int, dict] = {}

    def add_fragment(self, tc: dict) -> None:
        index = tc.get("index")
        if not isinstance(index, int):
            raise EnvelopeError("tool_call fragment without integer index")
        fn = tc.get("function") or {}
        if index not in self._calls:
            self._calls[index] = {
                "index": index,
                "id": tc.get("id") or "",
                "type": tc.get("type") or "function",
                "name": fn.get("name") or "",
                "arguments": [],
            }
            self._order.append(index)
        else:
            existing = self._calls[index]
            if tc.get("id"):
                if existing["id"] and tc["id"] != existing["id"]:
                    raise EnvelopeError(f"conflicting ids on index {index}")
                existing["id"] = tc["id"]
            if fn.get("name"):
                if existing["name"] and fn["name"] != existing["name"]:
                    raise EnvelopeError(f"conflicting names on index {index}")
                existing["name"] = fn["name"]
        args = fn.get("arguments")
        if isinstance(args, str):
            self._calls[index]["arguments"].append(args)
        elif args is not None:
            # R2: provider emitted arguments as a JSON object — normalize later;
            # record marker so normalization knows.
            self._calls[index]["arguments"].append(("__object__", args))

    def completed(self) -> list[CompletedToolCall]:
        out = []
        for idx in sorted(self._order):
            c = self._calls[idx]
            parts: list[str] = []
            for p in c["arguments"]:
                if isinstance(p, tuple):
                    obj = json.dumps(p[1], separators=(",", ":"))
                    parts.append(obj)
                else:
                    parts.append(p)
            out.append(
                CompletedToolCall(
                    index=idx,
                    id=c["id"],
                    name=c["name"],
                    arguments="".join(parts),
                )
            )
        return out

    @staticmethod
    def calls_valid(calls: list[CompletedToolCall]) -> bool:
        """Validate an already-computed completion list (O(n), not O(n²))."""
        try:
            for call in calls:
                if not call.id or not call.name:
                    return False
                if not isinstance(json.loads(call.arguments), dict):
                    return False
            return True
        except (json.JSONDecodeError, TypeError):
            return False

    def valid(self) -> bool:
        return self.calls_valid(self.completed())

    def __len__(self) -> int:
        return len(self._order)


def normalize_chunk(chunk: dict, state: dict | None = None) -> dict:
    """Normalize G3 regression shapes (R1-R3) into canonical form.

    R1: whole tool call in one chunk without `index` -> inject sequential indexes.
    R2: function.arguments emitted as object -> serialize to string.
    R3: tool_calls attached to `message` instead of `delta` in stream mode ->
        move onto delta; if that cannot be done cleanly, raise EnvelopeError.

    `state` carries the injected-index cursor ACROSS chunks of one stream, so a
    provider that omits `index` on continuation fragments still merges into the
    right call. Explicit integer indexes always pass through untouched (INV-2).
    """
    out = json.loads(json.dumps(chunk))  # deep copy without importing copy
    cursor = state if state is not None else {}

    def _fix_calls(calls: list | None) -> list | None:
        if calls is None:
            return calls
        for tc in calls:
            fn = tc.get("function")
            if isinstance(fn, dict) and isinstance(fn.get("arguments"), (dict, list)):
                fn["arguments"] = json.dumps(fn["arguments"], separators=(",", ":"))
            if not isinstance(tc.get("index"), int):
                opener = bool(tc.get("id")) or bool(isinstance(fn, dict) and fn.get("name"))
                if opener or "last_index" not in cursor:
                    tc["index"] = cursor.get("next_index", 0)
                else:
                    # continuation fragment (arguments only): stay on the open call
                    tc["index"] = cursor["last_index"]
            cursor["last_index"] = tc["index"]
            cursor["next_index"] = max(cursor.get("next_index", 0), tc["index"]) + 1
        return calls

    choices = out.get("choices")
    if isinstance(choices, list):
        for choice in choices:
            if not isinstance(choice, dict):
                continue
            msg = choice.get("message")
            delta = choice.get("delta")
            if isinstance(delta, dict) and delta.get("tool_calls") is not None:
                delta["tool_calls"] = _fix_calls(delta["tool_calls"])
            if isinstance(msg, dict) and isinstance(msg.get("tool_calls"), list):
                # R3: recover by moving message tool_calls onto delta
                if delta is None:
                    delta = {}
                    choice["delta"] = delta
                moved = _fix_calls(msg.pop("tool_calls"))
                if delta.get("tool_calls"):
                    raise EnvelopeError("tool_calls on both message and delta — unrecoverable R3 shape")
                delta["tool_calls"] = moved
    return out


def identity_rewriter(value: str) -> str:
    """Default rewriter — B6 vault replaces this."""
    return value


def rewrite_call_arguments(call: CompletedToolCall, rewriter=identity_rewriter) -> CompletedToolCall:
    """Rewrite every string VALUE inside parsed arguments (INV-1, INV-11).

    Keys are untouched; non-string JSON types pass through; unicode preserved
    via ensure_ascii=False. Token-lookup based (values rewritten atomically),
    never offset-based.
    """

    def walk(node):
        if isinstance(node, str):
            return rewriter(node)
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    parsed = json.loads(call.arguments)
    if not isinstance(parsed, dict):
        raise EnvelopeError(f"arguments for index {call.index} do not parse to an object")
    rewritten = walk(parsed)
    return CompletedToolCall(
        index=call.index,
        id=call.id,
        name=call.name,  # INV-4: byte-identical, never normalized
        arguments=json.dumps(rewritten, separators=(",", ":"), ensure_ascii=False),
    )


class StreamTransformer:
    """Consumes provider chunk dicts, yields LibreChat-conformant chunk dicts.

    Guarantees INV-5/6/7/8/9/10 on output. Tool calls are buffered and re-emitted
    as well-formed fragment sequences at stream end (permitted: custom endpoints
    execute tools only after the stream completes).
    """

    def __init__(self, rewriter=identity_rewriter):
        self.rewriter = rewriter
        self.buffer = ToolCallBuffer()
        self.role_sent = False
        self.finish_sent = False
        self.saw_content_or_calls = False
        self.provider_finish_reason: str | None = None
        self.drift_empty_tool_calls = 0
        self._norm_state: dict = {}

    def transform(self, chunk: dict) -> list[dict]:
        """Returns 0+ output chunks for one input chunk. Call finish() after last."""
        if not isinstance(chunk, dict) or not isinstance(chunk.get("choices"), list):
            logger.debug("dropping chunk without choices array")
            return []
        out: list[dict] = []
        for raw_choice in chunk["choices"]:
            if not isinstance(raw_choice, dict):
                continue
            norm = normalize_chunk({"choices": [raw_choice]}, self._norm_state)
            choice = norm["choices"][0]
            delta = choice.get("delta") or {}
            if isinstance(choice.get("finish_reason"), str):
                self.provider_finish_reason = choice["finish_reason"]

            content = delta.get("content")
            if content is not None:
                if not isinstance(content, str):
                    logger.warning("non-string delta.content dropped (INV-7)")
                else:
                    out.append(self._content_chunk(content))
                    self.saw_content_or_calls = True

            tcs = delta.get("tool_calls")
            if tcs:
                for tc in tcs:
                    self.buffer.add_fragment(tc)
                self.saw_content_or_calls = True

            msg = choice.get("message")
            if isinstance(msg, dict) and msg.get("content"):
                if isinstance(msg["content"], str):
                    out.append(self._content_chunk(msg["content"]))
                    self.saw_content_or_calls = True

        usage = chunk.get("usage")
        if usage is not None:
            self.pending_usage = usage
        return out

    def finish(self) -> list[dict]:
        """Terminal chunks: role-first already ensured; re-emit buffered calls,
        then exactly one finish_reason chunk, then usage if captured."""
        out: list[dict] = []
        if not self.role_sent and self.saw_content_or_calls:
            out.append(
                {
                    "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
                }
            )
            self.role_sent = True
        calls = self.buffer.completed()
        if calls and not ToolCallBuffer.calls_valid(calls):
            logger.error("invalid tool-call arguments; failing loudly rather than emitting half-envelope")
            raise EnvelopeError("completed tool call has invalid arguments")
        if not calls and self.provider_finish_reason == "tool_calls":
            # R4 drift: provider claimed tool_calls but emitted none — never emit
            # an empty tool_calls array; LibreChat would route TOOLS with nothing.
            self.drift_empty_tool_calls += 1
            logger.warning(
                "envelope_drift: finish_reason=tool_calls with zero accumulated tool calls "
                "(#14435 class) — emitting no tool_calls key"
            )
        for call in calls:
            fixed = rewrite_call_arguments(call, self.rewriter)
            out.append(
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {
                                "tool_calls": [
                                    {"index": fixed.index, "id": fixed.id, "type": "function",
                                     "function": {"name": fixed.name, "arguments": ""}}
                                ]
                            },
                            "finish_reason": None,
                        }
                    ]
                }
            )
            out.append(
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"tool_calls": [{"index": fixed.index, "function": {"arguments": fixed.arguments}}]},
                            "finish_reason": None,
                        }
                    ]
                }
            )
        # R5: valid calls are always passed through, even when the provider said
        # "stop"; LibreChat routes on the tool_calls array, not finish_reason.
        finish_reason = "tool_calls" if calls else "stop"
        out.append({"choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}]})
        self.finish_sent = True
        usage = getattr(self, "pending_usage", None)
        if usage is None:
            usage = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "prompt_tokens_details": {"cached_tokens": 0},
                "completion_tokens_details": {"reasoning_tokens": 0},
            }
        out.append({"choices": [], "usage": usage})
        return out

    def _content_chunk(self, text: str) -> dict:
        first = not self.role_sent
        self.role_sent = True
        delta: dict = {"content": text}
        if first:
            delta = {"role": "assistant", **delta}
        return {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]}

    async def transform_stream(self, provider_chunks: AsyncIterator[dict]) -> AsyncIterator[dict]:
        async for chunk in provider_chunks:
            for out in self.transform(chunk):
                yield out
        for out in self.finish():
            yield out


def looks_like_tool_call_content(text: str) -> bool:
    """G4 detector heuristic: tool-call-shaped JSON in content with no real calls."""
    s = text.strip()
    if not (s.startswith("{") and s.endswith("}")):
        return False
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        return False
    if not isinstance(obj, dict):
        return False
    return ("name" in obj and "arguments" in obj) or ("function" in obj and isinstance(obj["function"], dict))

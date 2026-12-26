"""Structural walk over LibreChat messages for the tool loop (WP-4).

Shared by the in-memory (`pipeline`) and durable (`persist`) anonymizers so both
scan exactly the same strings: message content (string or text parts),
`tool_calls[].function.arguments` VALUES, and `role:"tool"` results.

Envelope identity is never touched: `id`, `type`, `index`, `function.name` and
every JSON key pass through byte-identical (INV-1/3/4/11). Arguments that do not
parse as JSON (LibreChat's 400k truncation cuts them mid-object) fall back to a
plain text scan of the raw string.
"""

from __future__ import annotations

import json

SCANNED_ROLES = ("user", "tool", "assistant", "system")


def transform_arguments(raw: str, fn) -> str:
    """Apply `fn` to every string VALUE inside a JSON arguments string."""
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return fn(raw)
    if not isinstance(parsed, (dict, list)):
        return fn(raw)

    def walk(node):
        if isinstance(node, str):
            return fn(node)
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    walked = walk(parsed)
    if walked == parsed:
        return raw
    return json.dumps(walked, separators=(",", ":"), ensure_ascii=False)


def transform_message(msg: dict, fn) -> dict:
    """Return a copy of `msg` with `fn` applied to every scannable string."""
    if not isinstance(msg, dict) or msg.get("role") not in SCANNED_ROLES:
        return msg
    out = msg
    content = msg.get("content")
    if isinstance(content, str) and content:
        new = fn(content)
        if new != content:
            out = {**out, "content": new}
    elif isinstance(content, list):
        parts = []
        changed = False
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"]:
                new_text = fn(part["text"])
                changed = changed or new_text != part["text"]
                parts.append({**part, "text": new_text})
            else:
                parts.append(part)
        if changed:
            out = {**out, "content": parts}

    tool_calls = msg.get("tool_calls")
    if isinstance(tool_calls, list) and tool_calls:
        new_calls = []
        changed = False
        for tc in tool_calls:
            fn_obj = tc.get("function") if isinstance(tc, dict) else None
            if not isinstance(fn_obj, dict) or not isinstance(fn_obj.get("arguments"), str):
                new_calls.append(tc)
                continue
            raw = fn_obj["arguments"]
            new_raw = transform_arguments(raw, fn)
            if new_raw != raw:
                changed = True
                new_calls.append({**tc, "function": {**fn_obj, "arguments": new_raw}})
            else:
                new_calls.append(tc)
        if changed:
            out = {**out, "tool_calls": new_calls}
    return out

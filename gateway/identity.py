from __future__ import annotations

import base64
from dataclasses import dataclass


@dataclass(frozen=True)
class Identity:
    user_id: str | None = None
    email: str | None = None
    role: str | None = None
    conversation_id: str | None = None
    message_id: str | None = None
    org_id: str | None = None


_KEYS = {
    "x-librechat-user-id": "user_id",
    "x-librechat-user-email": "email",
    "x-librechat-user-role": "role",
    "x-librechat-conversation-id": "conversation_id",
    "x-librechat-message-id": "message_id",
    "x-librechat-org-id": "org_id",
}


def _decode(value: str) -> str:
    if value.startswith("b64:"):
        try:
            return base64.b64decode(value[4:], validate=True).decode("utf-8")
        except Exception:
            return ""  # malformed header -> treat as absent, never 500
    return value


def parse_identity(headers: dict[str, str]) -> Identity:
    lowered = {k.lower(): v for k, v in headers.items()}
    fields: dict[str, str | None] = {}
    for header, attr in _KEYS.items():
        raw = lowered.get(header)
        if raw is None or raw == "":
            fields[attr] = None
        else:
            fields[attr] = _decode(raw) or None
    return Identity(**fields)

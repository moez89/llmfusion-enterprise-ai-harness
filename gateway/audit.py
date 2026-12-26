"""Hash-chained audit writer (planning/04 B8, spec §8).

Every request writes one row BEFORE the response is released:

    (ts, user_id, org_id, conversation_id, message_id, model,
     direction, entity_counts_by_type, policy_version, vault_session_id,
     prev_hash, hash)

Values are NEVER stored — only entity-type counts. Conversation/message ids
may be absent (title calls, /models) and are recorded as empty strings.
The chain is per-deployment (single prev_hash head). Tamper-evidence:
recomputing sha256(prev_hash || canonical_payload) must match `hash`.

In-memory store is the default (tests + local). Persistent SQLite/Postgres
store is available via AuditStore for production.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field

POLICY_VERSION = "b4-lite-v1"
GENESIS = "0" * 64


@dataclass(frozen=True)
class AuditRecord:
    ts: float
    user_id: str
    org_id: str
    conversation_id: str
    message_id: str
    model: str
    direction: str  # inbound | outbound
    entity_counts: dict[str, int]
    policy_version: str
    vault_session_id: str
    prev_hash: str
    hash: str

    def payload_for_hash(self) -> str:
        """Canonical JSON of every field except `hash` itself."""
        d = asdict(self)
        d.pop("hash")
        return json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_hash(prev_hash: str, payload: str) -> str:
    return hashlib.sha256((prev_hash + payload).encode("utf-8")).hexdigest()


class AuditLog:
    """Append-only in-memory chain. Thread-unsafe by design (single-process)."""

    def __init__(self) -> None:
        self._rows: list[AuditRecord] = []

    def __len__(self) -> int:
        return len(self._rows)

    @property
    def head(self) -> str:
        return self._rows[-1].hash if self._rows else GENESIS

    def append(
        self,
        *,
        user_id: str | None,
        org_id: str | None = None,
        conversation_id: str | None = None,
        message_id: str | None = None,
        model: str,
        direction: str,
        entity_counts: dict[str, int] | None = None,
        vault_session_id: str = "",
        ts: float | None = None,
        policy_version: str = POLICY_VERSION,
    ) -> AuditRecord:
        prev = self.head
        # Build without hash, then hash the payload.
        draft = AuditRecord(
            ts=ts if ts is not None else time.time(),
            user_id=user_id or "",
            org_id=org_id or "",
            conversation_id=conversation_id or "",
            message_id=message_id or "",
            model=model,
            direction=direction,
            entity_counts=dict(entity_counts or {}),
            policy_version=policy_version,
            vault_session_id=vault_session_id,
            prev_hash=prev,
            hash="",  # placeholder, overwritten
        )
        digest = compute_hash(prev, draft.payload_for_hash())
        row = AuditRecord(**{**asdict(draft), "hash": digest})
        self._rows.append(row)
        return row

    def verify(self) -> bool:
        prev = GENESIS
        for row in self._rows:
            if row.prev_hash != prev:
                return False
            expected = compute_hash(prev, row.payload_for_hash())
            if expected != row.hash:
                return False
            prev = row.hash
        return True

    def export(self) -> list[dict]:
        return [asdict(r) for r in self._rows]

    def contains_plaintext(self, needle: str) -> bool:
        blob = json.dumps(self.export(), ensure_ascii=False)
        return needle in blob


_default = AuditLog()


def default_log() -> AuditLog:
    return _default


def reset_default() -> None:
    """Test helper — wipe the process-global log."""
    global _default
    _default = AuditLog()

"""Vault + tokenization for LLM Fusion (planning/04 B6, in-memory tier).

Design per planning/02 §8:
- Deterministic tokens: HMAC-SHA256(secret, normalized value) -> `<TYPE_HASH8>`
  so re-anonymization survives TTL expiry without leaking the value.
- Reversible entities live in a session vault (ChaCha20-style envelope deferred:
  values stored server-side, keyed by session; Postgres persistence is the next
  slice — this module defines the interface the DB layer will implement).
- Irreversible-policy entities NEVER enter the vault (token only).
- Tier-aware TTL with refresh-on-touch and an idle ceiling: council
  quick/balanced 5 min; high/reasoning 10 min; agent loops refresh on every
  request sharing the conversation id, ceiling 60 min.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass, field

from .config import DEV_SECRET_HMAC, require_secret

TTL_QUICK = 300          # council-quick / balanced
TTL_HIGH = 600           # council-high / reasoning
TTL_AGENT_CEILING = 3600 # agent-loop idle ceiling


@dataclass
class VaultEntry:
    token: str
    value: str
    entity_type: str
    created_at: float
    expires_at: float


class VaultSession:
    """One conversation's token<->value map. NOT thread-safe across processes;
    the Postgres-backed store will replace this for multi-replica deploys."""

    def __init__(self, ttl_seconds: int = TTL_QUICK, now: float | None = None):
        self.ttl_seconds = ttl_seconds
        self._by_token: dict[str, VaultEntry] = {}
        self._now = now if now is not None else time.time

    def put(self, value: str, entity_type: str) -> str:
        """Store or return existing deterministic token for `value`."""
        token = tokenize(value, entity_type)
        existing = self._by_token.get(token)
        now = self._now()
        if existing is not None:
            existing.expires_at = max(existing.expires_at, now + self.ttl_seconds)
            return token
        self._by_token[token] = VaultEntry(
            token=token,
            value=value,
            entity_type=entity_type,
            created_at=now,
            expires_at=now + self.ttl_seconds,
        )
        return token

    def resolve(self, token: str) -> str | None:
        """De-anonymize; refresh-on-touch. Returns None for unknown/expired."""
        entry = self._by_token.get(token)
        if entry is None:
            return None
        now = self._now()
        if now >= entry.expires_at:
            del self._by_token[token]
            return None
        # refresh-on-touch: extend by this session's own TTL, capped at the
        # agent-loop idle ceiling.
        entry.expires_at = min(now + self.ttl_seconds, now + TTL_AGENT_CEILING)
        return entry.value

    def sweep_expired(self) -> int:
        now = self._now()
        expired = [t for t, e in self._by_token.items() if now >= e.expires_at]
        for t in expired:
            del self._by_token[t]
        return len(expired)

    def __len__(self) -> int:
        return len(self._by_token)


# No hardcoded default: the secret comes from FUSION_VAULT_KEY, or from the
# dev fallback only when FUSION_ALLOW_DEV_SECRETS=1 (F5).
_SECRET: bytes | None = None


def set_secret(secret: bytes | None) -> None:
    global _SECRET
    _SECRET = secret


def _secret() -> bytes:
    if _SECRET is not None:
        return _SECRET
    return require_secret("FUSION_VAULT_KEY", DEV_SECRET_HMAC)


def tokenize(value: str, entity_type: str) -> str:
    digest = hmac.new(_secret(), value.encode("utf-8"), hashlib.sha256).hexdigest()[:12].upper()
    prefix = "".join(w[0] for w in entity_type.split("_")[:3]).upper() or "ENT"
    return f"<{prefix}_{digest}>"


class Tokenizer:
    """Detects nothing itself (detection is detector.py + the NER sidecar); given detected spans it
    replaces values with deterministic tokens via the session vault."""

    def __init__(self, session: VaultSession):
        self.session = session

    def anonymize_text(self, text: str, detections: list[tuple[str, str]]) -> str:
        """detections: list of (entity_type, literal_value). Longest-first to
        avoid nested-replacement corruption."""
        result = text
        for entity_type, value in sorted(detections, key=lambda d: -len(d[1])):
            if not value or value not in result:
                continue
            token = self.session.put(value, entity_type)
            result = result.replace(value, token)
        return result

    def deanonymize_text(self, text: str) -> tuple[str, list[str]]:
        """Replace known tokens back to values. Returns (text, unresolved_tokens)."""
        unresolved: list[str] = []
        result = text

        def _sub(match_value: str) -> str | None:
            return self.session.resolve(match_value)

        # scan for <PREFIX_HEX> shaped tokens present in the vault
        import re

        for m in re.finditer(r"<[A-Z]{1,3}_[0-9A-F]{12}>", text):
            token = m.group(0)
            value = _sub(token)
            if value is None:
                unresolved.append(token)
            else:
                result = result.replace(token, value)
        return result, unresolved


@dataclass
class SessionRegistry:
    """conversation_id -> VaultSession. TTL policy selected by model spec."""
    default_ttl: int = TTL_QUICK
    sessions: dict[str, VaultSession] = field(default_factory=dict)

    def get(self, conversation_id: str, ttl_seconds: int | None = None) -> VaultSession:
        s = self.sessions.get(conversation_id)
        if s is None:
            s = VaultSession(ttl_seconds=ttl_seconds or self.default_ttl)
            self.sessions[conversation_id] = s
        return s

    def drop(self, conversation_id: str) -> None:
        self.sessions.pop(conversation_id, None)

    def sweep_expired(self) -> int:
        """Drop expired entries across all sessions; empty sessions are removed.
        Returns the number of entries swept."""
        swept = 0
        for cid in list(self.sessions):
            sess = self.sessions[cid]
            swept += sess.sweep_expired()
            if len(sess) == 0:
                del self.sessions[cid]
        return swept

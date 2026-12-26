"""Durable vault + audit for the live gateway path.

Enabled when FUSION_DATABASE_URL or DATABASE_URL_FUSION is set.
Neon/Postgres (asyncpg) in prod; sqlite+aiosqlite in tests.

In-memory vault/audit remain the default so existing unit tests stay isolated.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time

from sqlalchemy import text as sql_text
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import Column, Float, Integer, String, Text, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from dataclasses import asdict
from .audit import AuditRecord, GENESIS, POLICY_VERSION, compute_hash
from .detector import detect
from .msgscan import transform_message
from .ner import detect_ner_map, ner_enabled
from .config import DEV_SECRET_FERNET, require_secret
from .vault import set_secret, tokenize
from .vault_store import Base, PersistentVault, VaultEntryRow  # noqa: F401  (create_all)


class AuditRow(Base):
    __tablename__ = "fusion_audit_log"

    seq = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(Float, nullable=False)
    user_id = Column(String(256), nullable=False, default="")
    org_id = Column(String(256), nullable=False, default="")
    conversation_id = Column(String(256), nullable=False, default="")
    message_id = Column(String(256), nullable=False, default="")
    model = Column(String(128), nullable=False)
    direction = Column(String(16), nullable=False)
    entity_counts = Column(Text, nullable=False, default="{}")
    policy_version = Column(String(64), nullable=False)
    vault_session_id = Column(String(256), nullable=False, default="")
    prev_hash = Column(String(64), nullable=False)
    hash = Column(String(64), nullable=False)


class UsageRow(Base):
    """Per-request provider token usage for PAYG attribution (no PII)."""

    __tablename__ = "fusion_usage"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(Float, nullable=False)
    org_id = Column(String(256), nullable=False, default="")
    user_id = Column(String(256), nullable=False, default="")
    model = Column(String(128), nullable=False)
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)


_engine: AsyncEngine | None = None
_vault: PersistentVault | None = None


def persist_enabled() -> bool:
    return bool(os.getenv("FUSION_DATABASE_URL") or os.getenv("DATABASE_URL_FUSION"))


def _raw_url() -> str:
    return (os.getenv("FUSION_DATABASE_URL") or os.getenv("DATABASE_URL_FUSION") or "").strip()


def _normalize_url(url: str) -> tuple[str, dict]:
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://") and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    connect_args: dict = {}
    parts = urlsplit(url)
    if parts.query:
        q = parts.query.lower()
        if "sslmode" in q or "channel_binding" in q or "ssl=" in q:
            connect_args = {"ssl": True}
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    return url, connect_args


def reset_persist() -> None:
    """Test helper — drop the process-global engine."""
    global _engine, _vault
    _engine = None
    _vault = None


_ensure_lock = asyncio.Lock()


async def _ensure() -> PersistentVault:
    if _vault is not None:
        return _vault
    async with _ensure_lock:
        if _vault is not None:
            return _vault
        return await _ensure_locked()


async def _ensure_locked() -> PersistentVault:
    global _engine, _vault
    raw = _raw_url()
    if not raw:
        raise RuntimeError("persist requested but no FUSION_DATABASE_URL / DATABASE_URL_FUSION")
    url, connect_args = _normalize_url(raw)
    secret = require_secret("FUSION_VAULT_KEY", DEV_SECRET_FERNET)
    set_secret(secret)
    kwargs = {"echo": False}
    if connect_args:
        kwargs["connect_args"] = connect_args
    if url.startswith("postgresql"):
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = 300
    engine = create_async_engine(url, **kwargs)
    vault = PersistentVault(engine, secret=secret)
    # publish only once the schema exists — concurrent callers take the fast path
    await vault.create_tables()
    _engine, _vault = engine, vault
    return vault


async def anonymize_messages_p(
    messages: list[dict], session_key: str, ttl_seconds: int = 300
) -> tuple[list[dict], dict[str, int]]:
    vault = await _ensure()
    counts: dict[str, int] = {}
    found: dict[str, str] = {}

    scanned: list[str] = []
    if ner_enabled():
        for msg in messages:
            transform_message(msg, lambda t: (scanned.append(t), t)[1])
    ner_by_text = await detect_ner_map(scanned)

    def _collect(text: str) -> str:
        for d in detect(text) + ner_by_text.get(text, []):
            found.setdefault(d.value, d.entity_type)
            counts[d.entity_type] = counts.get(d.entity_type, 0) + 1
        return text

    for msg in messages:
        transform_message(msg, _collect)

    tokens: dict[str, str] = {}
    for value, entity_type in sorted(found.items(), key=lambda kv: -len(kv[0])):
        tokens[value] = await vault.put(session_key, value, entity_type, ttl_seconds=ttl_seconds)

    ordered = sorted(tokens, key=len, reverse=True)

    def _apply(text: str) -> str:
        for value in ordered:
            if value in text:
                text = text.replace(value, tokens[value])
        return text

    out = [transform_message(msg, _apply) for msg in messages] if tokens else list(messages)
    return out, counts


_TOKEN_RE = re.compile(r"<[A-Z]{1,3}_[0-9A-F]{12}>")


async def deanonymize_text_p(text: str, session_key: str) -> tuple[str, list[str]]:
    vault = await _ensure()
    unresolved: list[str] = []
    result = text
    for m in _TOKEN_RE.finditer(text):
        token = m.group(0)
        value = await vault.resolve(session_key, token)
        if value is None:
            unresolved.append(token)
        else:
            result = result.replace(token, value)
    return result, unresolved


# The audit chain is deployment-wide (a single prev_hash head), so appends are
# serialized on one key: a Postgres transaction-scoped advisory lock in prod,
# a process lock on single-writer dialects (sqlite in tests).
_AUDIT_LOCK_KEY = int.from_bytes(
    hashlib.sha256(b"fusion_audit_chain").digest()[:8], "big"
) & ((1 << 63) - 1)
_audit_lock = asyncio.Lock()


async def audit_append_p(
    *,
    user_id: str | None,
    conversation_id: str | None = None,
    message_id: str | None = None,
    model: str,
    direction: str,
    entity_counts: dict[str, int] | None = None,
    vault_session_id: str = "",
    org_id: str | None = None,
) -> AuditRecord:
    vault = await _ensure()
    assert vault.engine is not None
    is_pg = vault.engine.dialect.name.startswith("postgres")
    maker = sessionmaker(vault.engine, class_=AsyncSession, expire_on_commit=False)
    fields = dict(
        user_id=user_id, conversation_id=conversation_id, message_id=message_id,
        model=model, direction=direction, entity_counts=entity_counts,
        vault_session_id=vault_session_id, org_id=org_id,
    )
    if is_pg:
        return await _audit_append_locked(maker, pg=True, **fields)
    async with _audit_lock:
        return await _audit_append_locked(maker, pg=False, **fields)


async def _audit_append_locked(
    maker,
    *,
    pg: bool,
    user_id: str | None,
    conversation_id: str | None,
    message_id: str | None,
    model: str,
    direction: str,
    entity_counts: dict[str, int] | None,
    vault_session_id: str,
    org_id: str | None,
) -> AuditRecord:
    async with maker() as db:
        if pg:
            await db.execute(
                sql_text("SELECT pg_advisory_xact_lock(:key)"), {"key": _AUDIT_LOCK_KEY}
            )
        prev_row = (await db.execute(select(AuditRow).order_by(AuditRow.seq.desc()).limit(1))).scalar_one_or_none()
        prev = prev_row.hash if prev_row is not None else GENESIS
        draft = AuditRecord(
            ts=time.time(),
            user_id=user_id or "",
            org_id=org_id or "",
            conversation_id=conversation_id or "",
            message_id=message_id or "",
            model=model,
            direction=direction,
            entity_counts=dict(entity_counts or {}),
            policy_version=POLICY_VERSION,
            vault_session_id=vault_session_id,
            prev_hash=prev,
            hash="",
        )
        digest = compute_hash(prev, draft.payload_for_hash())
        row = AuditRecord(**{**asdict(draft), "hash": digest})
        db.add(
            AuditRow(
                ts=row.ts,
                user_id=row.user_id,
                org_id=row.org_id,
                conversation_id=row.conversation_id,
                message_id=row.message_id,
                model=row.model,
                direction=row.direction,
                entity_counts=json.dumps(row.entity_counts, sort_keys=True),
                policy_version=row.policy_version,
                vault_session_id=row.vault_session_id,
                prev_hash=row.prev_hash,
                hash=row.hash,
            )
        )
        await db.commit()
    return row


async def usage_record_p(
    *,
    org_id: str | None,
    user_id: str | None,
    model: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
) -> None:
    """Best-effort usage row for PAYG attribution. Failure must NOT fail the
    request — usage is telemetry, not a compliance gate."""
    try:
        vault = await _ensure()
        maker = sessionmaker(vault.engine, class_=AsyncSession, expire_on_commit=False)
        async with maker() as db:
            db.add(
                UsageRow(
                    ts=time.time(),
                    org_id=org_id or "",
                    user_id=user_id or "",
                    model=model,
                    prompt_tokens=int(prompt_tokens or 0),
                    completion_tokens=int(completion_tokens or 0),
                )
            )
            await db.commit()
    except Exception:
        # never let metering break the chat path
        pass


def _row_to_record(r) -> AuditRecord:
    return AuditRecord(
        ts=r.ts,
        user_id=r.user_id,
        org_id=r.org_id,
        conversation_id=r.conversation_id,
        message_id=r.message_id,
        model=r.model,
        direction=r.direction,
        entity_counts=json.loads(r.entity_counts),
        policy_version=r.policy_version,
        vault_session_id=r.vault_session_id,
        prev_hash=r.prev_hash,
        hash=r.hash,
    )


async def verify_chain_p() -> dict:
    """Full offline-style recompute of the hash chain. Returns
    {rows, valid, first_bad_seq} — valid only when every prev_hash links and
    every hash recomputes from genesis."""
    vault = await _ensure()
    maker = sessionmaker(vault.engine, class_=AsyncSession, expire_on_commit=False)
    async with maker() as db:
        rows = (await db.execute(select(AuditRow).order_by(AuditRow.seq.asc()))).scalars().all()
    prev = GENESIS
    for r in rows:
        if r.prev_hash != prev:
            return {"rows": len(rows), "valid": False, "first_bad_seq": r.seq}
        if compute_hash(prev, _row_to_record(r).payload_for_hash()) != r.hash:
            return {"rows": len(rows), "valid": False, "first_bad_seq": r.seq}
        prev = r.hash
    return {"rows": len(rows), "valid": True, "first_bad_seq": None}

"""Postgres-ready vault store (planning/04 B6 persistence increment).

Same interface as the in-memory VaultSession, backed by SQLAlchemy async
(works on Postgres in prod via DATABASE_URL_FUSION, SQLite/aiosqlite in tests
— no Docker needed). Schema:

  fusion_vault_entries(
    token TEXT, entity_type TEXT, value_enc TEXT,
    created_at REAL, expires_at REAL,
    PRIMARY KEY (session_key, token)
  )

Values are stored encrypted-at-rest with Fernet (symmetric, key from env
FUSION_VAULT_KEY). Deterministic tokens still come from HMAC so anonymization
is stable; only the vault's plaintext mapping is protected.

Session scoping: (org, user, conversation) -> session_key string.
"""

from __future__ import annotations

import base64
import hashlib
import os
import time

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Column, Float, String, delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


class VaultEntryRow(Base):
    __tablename__ = "fusion_vault_entries"

    session_key = Column(String(256), primary_key=True)
    token = Column(String(128), primary_key=True)
    entity_type = Column(String(64), nullable=False)
    value_enc = Column(String(512), nullable=False)
    created_at = Column(Float, nullable=False)
    expires_at = Column(Float, nullable=False)


def _fernet_from_secret(secret: bytes) -> Fernet:
    # Derive a stable 32-byte key from any secret via SHA-256, urlsafe-b64 it.
    key = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(key)


class PersistentVault:
    """Async vault bound to one session_key."""

    def __init__(self, engine: AsyncEngine, secret: bytes, ttl_seconds: int = 300):
        self.engine = engine
        self._f = _fernet_from_secret(secret)
        self.ttl_seconds = ttl_seconds
        self._maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def create_tables(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def put(
        self,
        session_key: str,
        value: str,
        entity_type: str,
        now: float | None = None,
        ttl_seconds: int | None = None,
    ) -> str:
        from gateway.vault import tokenize

        token = tokenize(value, entity_type)
        enc = self._f.encrypt(value.encode("utf-8")).decode("ascii")
        ts = now if now is not None else time.time()
        ttl = ttl_seconds if ttl_seconds is not None else self.ttl_seconds
        async with self._maker() as db:
            row = await db.get(VaultEntryRow, {"session_key": session_key, "token": token})
            if row is None:
                db.add(VaultEntryRow(
                    session_key=session_key, token=token, entity_type=entity_type,
                    value_enc=enc, created_at=ts, expires_at=ts + ttl,
                ))
            else:
                row.value_enc = enc
                row.expires_at = max(row.expires_at, ts + ttl)
            await db.commit()
        return token

    async def resolve(self, session_key: str, token: str, now: float | None = None) -> str | None:
        ts = now if now is not None else time.time()
        async with self._maker() as db:
            row = await db.get(VaultEntryRow, {"session_key": session_key, "token": token})
            if row is None or ts >= row.expires_at:
                return None
            try:
                return self._f.decrypt(row.value_enc.encode("ascii")).decode("utf-8")
            except InvalidToken:
                return None  # wrong key — fail closed, never leak ciphertext garbage

    async def sweep_expired(self, now: float | None = None) -> int:
        ts = now if now is not None else time.time()
        async with self._maker() as db:
            result = await db.execute(
                delete(VaultEntryRow).where(VaultEntryRow.expires_at <= ts)
            )
            await db.commit()
            return result.rowcount or 0


async def make_sqlite_vault(path: str = ":memory:", secret: bytes = b"dev") -> tuple[PersistentVault, AsyncEngine]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{path}")
    v = PersistentVault(engine, secret=secret)
    await v.create_tables()
    return v, engine

"""Per-org BYOK + gateway keys (enterprise trial slice).

One row per org:
  org_id, display_name, gateway_key_hash (+ gateway_key_masked for display),
  created_at, updated_at, enabled,
  byok_key_enc (Fernet-encrypted, nullable when using the platform pool)

Identity headers from LibreChat:
  X-LibreChat-Org-Id      -> which org (falls back to "default" so
                              single-tenant trials work out of the box)
  X-LibreChat-User-Role   -> admin|user (admin may manage keys)

Security posture:
- Org gateway keys are full 256-bit random tokens, stored ONLY as SHA-256
  hashes; the plaintext is revealed once at create/rotate time.
- Legacy rows written before WP-3 hold a plaintext key; they are migrated to
  the hash on first lookup (see `org_by_key`).
- BYOK provider keys are encrypted at rest with FUSION_VAULT_KEY and are
  NEVER returned in plaintext by any endpoint (masked preview only).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Boolean, Column, Float, String, Text, inspect as sa_inspect, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.orm import sessionmaker

from .config import DEV_SECRET_FERNET, require_secret
from .vault_store import Base


class OrgRow(Base):
    __tablename__ = "fusion_orgs"

    org_id = Column(String(128), primary_key=True)
    display_name = Column(String(256), nullable=False, default="")
    # legacy plaintext column: kept (existing NOT NULL schemas) but blanked on migration
    gateway_key = Column(String(256), nullable=False, default="")
    gateway_key_hash = Column(String(64), nullable=True)
    gateway_key_masked = Column(String(64), nullable=True)
    created_at = Column(Float, nullable=False)
    updated_at = Column(Float, nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    byok_key_enc = Column(Text, nullable=True)


def _fernet() -> Fernet:
    secret = require_secret("FUSION_VAULT_KEY", DEV_SECRET_FERNET)
    key = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(key)


def new_org_key() -> str:
    return "fgk_" + secrets.token_urlsafe(32)


def hash_org_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def mask_org_key(key: str) -> str:
    if len(key) <= 12:
        return "****"
    return key[:8] + "…" + key[-4:]


# Hot-path store cache: create_tables (create_all + column backfill) must not
# run per request. One initialized OrgStore per engine.
_stores: dict[int, "OrgStore"] = {}


async def get_store(engine: AsyncEngine) -> "OrgStore":
    store = _stores.get(id(engine))
    if store is None:
        store = OrgStore(engine)
        await store.create_tables()
        _stores[id(engine)] = store
    return store


def _add_missing_columns(conn) -> None:
    """create_all never alters an existing table — add the WP-3 columns in place."""
    cols = {c["name"] for c in sa_inspect(conn).get_columns(OrgRow.__tablename__)}
    for name in ("gateway_key_hash", "gateway_key_masked"):
        if name not in cols:
            conn.exec_driver_sql(
                f"ALTER TABLE {OrgRow.__tablename__} ADD COLUMN {name} VARCHAR(64)"
            )


class OrgStore:
    """Async org registry bound to a PersistentVault-style engine."""

    def __init__(self, engine: AsyncEngine):
        self.engine = engine
        self._f = _fernet()
        self._maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def create_tables(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(_add_missing_columns)

    async def ensure_org(self, org_id: str, display_name: str = "") -> tuple[OrgRow, str | None]:
        """Idempotent create — a first request from a new org seeds it with a
        fresh gateway key so trials start zero-config. Returns (row, plaintext);
        the plaintext is None when the org already existed (hash-only storage)."""
        async with self._maker() as db:
            row = await db.get(OrgRow, org_id)
            if row is not None:
                return row, None
            key = new_org_key()
            row = OrgRow(
                org_id=org_id,
                display_name=display_name or org_id,
                gateway_key="",
                gateway_key_hash=hash_org_key(key),
                gateway_key_masked=mask_org_key(key),
                created_at=time.time(),
                updated_at=time.time(),
                enabled=True,
            )
            db.add(row)
            await db.commit()
            await db.refresh(row)
            return row, key

    async def rotate(self, org_id: str) -> tuple[OrgRow, str] | None:
        """Replace the stored hash — the previous key stops working at once."""
        async with self._maker() as db:
            row = await db.get(OrgRow, org_id)
            if row is None:
                return None
            key = new_org_key()
            row.gateway_key = ""
            row.gateway_key_hash = hash_org_key(key)
            row.gateway_key_masked = mask_org_key(key)
            row.updated_at = time.time()
            await db.commit()
            await db.refresh(row)
            return row, key

    async def org_by_key_hash(self, key_hash: str) -> OrgRow | None:
        async with self._maker() as db:
            return (
                await db.execute(select(OrgRow).where(OrgRow.gateway_key_hash == key_hash))
            ).scalars().first()

    async def org_by_key(self, key: str) -> OrgRow | None:
        """Hash lookup, with a one-time migration pass over legacy plaintext rows."""
        digest = hash_org_key(key)
        row = await self.org_by_key_hash(digest)
        if row is not None:
            return row
        return await self._migrate_legacy_rows(digest)

    async def _migrate_legacy_rows(self, digest: str) -> OrgRow | None:
        async with self._maker() as db:
            rows = (
                await db.execute(select(OrgRow).where(OrgRow.gateway_key != ""))
            ).scalars().all()
            match = None
            for r in rows:
                plaintext = r.gateway_key or ""
                if not plaintext:
                    continue
                r.gateway_key_hash = hash_org_key(plaintext)
                r.gateway_key_masked = mask_org_key(plaintext)
                r.gateway_key = ""
                if hmac.compare_digest(r.gateway_key_hash, digest):
                    match = r
            if rows:
                await db.commit()
            return match

    async def get(self, org_id: str) -> OrgRow | None:
        async with self._maker() as db:
            return await db.get(OrgRow, org_id)

    async def set_enabled(self, org_id: str, enabled: bool) -> OrgRow | None:
        async with self._maker() as db:
            row = await db.get(OrgRow, org_id)
            if row is not None:
                row.enabled = enabled
                row.updated_at = time.time()
                await db.commit()
                await db.refresh(row)
            return row

    async def set_byok(self, org_id: str, provider_key: str) -> OrgRow | None:
        """Encrypt and store the provider key. Empty string clears it (pool)."""
        async with self._maker() as db:
            row = await db.get(OrgRow, org_id)
            if row is None:
                return None
            if provider_key:
                row.byok_key_enc = self._f.encrypt(provider_key.encode("utf-8")).decode("ascii")
            else:
                row.byok_key_enc = None
            row.updated_at = time.time()
            await db.commit()
            await db.refresh(row)
            return row

    def decrypt_byok(self, row: OrgRow) -> str | None:
        if not row.byok_key_enc:
            return None
        try:
            return self._f.decrypt(row.byok_key_enc.encode("ascii")).decode("utf-8")
        except InvalidToken:
            return None  # wrong key — fail closed, never leak garbage

    async def byok_key_for(self, org_id: str) -> str | None:
        row = await self.get(org_id)
        if row is None:
            return None
        return self.decrypt_byok(row)

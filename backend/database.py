"""Async SQLAlchemy engine and session factory."""

from urllib.parse import urlsplit, urlunsplit
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from .config import DATABASE_URL

# Normalize the URL to use the asyncpg driver.
# Railway/Neon often provide plain postgresql:// or postgres:// URLs.
_url = DATABASE_URL
if _url.startswith("postgres://"):
    _url = _url.replace("postgres://", "postgresql+asyncpg://", 1)
elif _url.startswith("postgresql://") and "+asyncpg" not in _url:
    _url = _url.replace("postgresql://", "postgresql+asyncpg://", 1)

# asyncpg does NOT accept libpq query params (sslmode, channel_binding, etc.).
# Neon's connection string looks like:
#   ...neon.tech/neondb?sslmode=require&channel_binding=require
# Strip the entire query string and translate SSL into connect_args, otherwise
# the leftover params get glued onto the database name and connection fails.
_connect_args = {}
_parts = urlsplit(_url)
if _parts.query:
    _q = _parts.query.lower()
    if "sslmode" in _q or "channel_binding" in _q or "ssl=" in _q:
        _connect_args = {"ssl": True}
    _url = urlunsplit((_parts.scheme, _parts.netloc, _parts.path, "", ""))

# `pool_pre_ping` checks each checked-out connection with a quick SELECT 1
# (catches connections the DB silently closed). `pool_recycle` proactively
# discards connections older than 5 minutes — Railway / Cloudflare / managed
# Postgres providers will silently RST idle TCP connections in the 5-15
# minute range, and without recycling we hand those dead sockets out to
# the next request, which manifests as TCP_INVALID / NO_SOCKET in the
# network trace and as hung/failed queries in the application.
engine = create_async_engine(
    _url,
    echo=False,
    pool_pre_ping=True,
    pool_recycle=300,
    connect_args=_connect_args,
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def create_tables():
    """Create all tables and run idempotent ALTER TABLE migrations for columns
    added after the initial schema. Used for development AND production —
    Alembic was never set up, and `create_all` does not add new columns to
    existing tables, so we patch in additive changes here."""
    from sqlalchemy import text
    async with engine.begin() as conn:
        from . import models  # noqa: F401 - ensure models are registered
        await conn.run_sync(Base.metadata.create_all)
        # Idempotent additive migrations (PostgreSQL):
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "default_council_id VARCHAR(36) REFERENCES councils(id) ON DELETE SET NULL"
        ))
        # 3-tier pricing restructure: per-plan markup, fair-use cap, PAYG min top-up.
        await conn.execute(text(
            "ALTER TABLE plans ADD COLUMN IF NOT EXISTS "
            "markup_basis_points INTEGER NOT NULL DEFAULT 4000"
        ))
        await conn.execute(text(
            "ALTER TABLE plans ADD COLUMN IF NOT EXISTS monthly_spend_cap_cents INTEGER"
        ))
        await conn.execute(text(
            "ALTER TABLE plans ADD COLUMN IF NOT EXISTS min_topup_cents INTEGER"
        ))
        await conn.execute(text(
            "ALTER TABLE user_subscriptions ADD COLUMN IF NOT EXISTS "
            "spend_used_this_period_cents INTEGER NOT NULL DEFAULT 0"
        ))
        # Referral program: per-user code + who referred them.
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_code VARCHAR(16)"
        ))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_referral_code "
            "ON users (referral_code)"
        ))
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS referred_by_user_id VARCHAR(36)"
        ))
        # Folders: organise conversations into user-created folders (the folders
        # table itself is created by create_all above).
        await conn.execute(text(
            "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS folder_id VARCHAR(36)"
        ))
        await conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_conversations_folder_id "
            "ON conversations (folder_id)"
        ))
        # Code Review: GitHub connection moved from a stored OAuth token to a
        # GitHub App installation id. Reshape any pre-existing (dev-only) table.
        await conn.execute(text(
            "ALTER TABLE github_connections ADD COLUMN IF NOT EXISTS installation_id VARCHAR(64)"
        ))
        await conn.execute(text(
            "ALTER TABLE github_connections ADD COLUMN IF NOT EXISTS github_account VARCHAR(255)"
        ))
        await conn.execute(text(
            "ALTER TABLE github_connections ADD COLUMN IF NOT EXISTS account_type VARCHAR(32)"
        ))
        # Drop NOT NULL on the now-unused token column if it lingers from the
        # earlier shape, so inserts that omit it don't fail.
        await conn.execute(text(
            "DO $$ BEGIN "
            "IF EXISTS (SELECT 1 FROM information_schema.columns "
            "WHERE table_name='github_connections' AND column_name='access_token_enc') THEN "
            "ALTER TABLE github_connections ALTER COLUMN access_token_enc DROP NOT NULL; "
            "END IF; END $$;"
        ))
        # Resumable generation: track in-flight council runs so a client that
        # closes the tab can reconnect and the assistant message is persisted
        # progressively rather than lost on disconnect.
        await conn.execute(text(
            "ALTER TABLE messages ADD COLUMN IF NOT EXISTS "
            "status VARCHAR(20) NOT NULL DEFAULT 'complete'"
        ))
        await conn.execute(text(
            "ALTER TABLE messages ADD COLUMN IF NOT EXISTS error TEXT"
        ))
        # Admin dashboard: raw (pre-markup) provider cost per query.
        await conn.execute(text(
            "ALTER TABLE query_logs ADD COLUMN IF NOT EXISTS raw_cost_cents INTEGER"
        ))
        # MFA: encrypted TOTP secret, enabled flag, hashed backup codes.
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE"
        ))
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_secret_enc VARCHAR(512)"
        ))
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS mfa_backup_codes_hash VARCHAR(2048)"
        ))
        # OAuth: make password_hash nullable for OAuth-only users.
        await conn.execute(text(
            "ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL"
        ))
        # Option C — chairman-as-advisor flow. turn_type distinguishes
        # full council fan-outs from chairman-only follow-ups and
        # clarification rounds; escalation_* track the rerun-suggestion
        # workflow. Defaults backfill legacy rows correctly: every
        # existing assistant message was a council_run, never escalated.
        await conn.execute(text(
            "ALTER TABLE messages ADD COLUMN IF NOT EXISTS "
            "turn_type VARCHAR(32) NOT NULL DEFAULT 'council_run'"
        ))
        await conn.execute(text(
            "ALTER TABLE messages ADD COLUMN IF NOT EXISTS "
            "escalation_suggested BOOLEAN NOT NULL DEFAULT FALSE"
        ))
        await conn.execute(text(
            "ALTER TABLE messages ADD COLUMN IF NOT EXISTS "
            "escalation_accepted BOOLEAN"
        ))
        # Code Review: status state machine gained `running` and `failed`
        # states, and failures now persist an error_message so the history
        # list can surface them instead of letting the row vanish.
        await conn.execute(text(
            "ALTER TABLE code_reviews ADD COLUMN IF NOT EXISTS error_message TEXT"
        ))
        # Rolling-credits model: monthly credit grants for subscription plans
        # land in the same balance PAYG uses; the partial unique index on the
        # granting invoice id makes duplicate Stripe webhook deliveries
        # race-proof (second insert fails, Stripe retries, pre-check skips).
        await conn.execute(text(
            "ALTER TABLE plans ADD COLUMN IF NOT EXISTS monthly_credit_grant_cents INTEGER"
        ))
        await conn.execute(text(
            "ALTER TABLE credit_transactions ADD COLUMN IF NOT EXISTS stripe_invoice_id VARCHAR(255)"
        ))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_transactions_stripe_invoice "
            "ON credit_transactions (stripe_invoice_id) WHERE stripe_invoice_id IS NOT NULL"
        ))

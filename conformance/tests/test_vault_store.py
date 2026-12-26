import pytest

from gateway import vault as vmod
from gateway.vault_store import make_sqlite_vault


@pytest.fixture(autouse=True)
def fresh_secret():
    old = vmod._SECRET
    vmod.set_secret(b"test-secret")
    yield
    vmod.set_secret(old)


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


@pytest.mark.asyncio
async def test_put_resolve_roundtrip():
    v, engine = await make_sqlite_vault()
    tok = await v.put("org1|u1|convA", "+971501234567", "PHONE")
    assert await v.resolve("org1|u1|convA", tok) == "+971501234567"
    await engine.dispose()


@pytest.mark.asyncio
async def test_sessions_are_isolated():
    v, engine = await make_sqlite_vault()
    tok = await v.put("sA", "secret-a", "NAME")
    # same token in session B (deterministic HMAC) but no entry there
    assert await v.resolve("sB", tok) is None
    assert await v.resolve("sA", tok) == "secret-a"
    await engine.dispose()


@pytest.mark.asyncio
async def test_ttl_expiry_fails_closed():
    clock = FakeClock()
    v, engine = await make_sqlite_vault()
    v.ttl_seconds = 10
    tok = await v.put("sA", "v", "NAME", now=clock())
    clock.advance(11)
    assert await v.resolve("sA", tok, now=clock()) is None
    await engine.dispose()


@pytest.mark.asyncio
async def test_refresh_extends_expiry():
    clock = FakeClock()
    v, engine = await make_sqlite_vault()
    v.ttl_seconds = 10
    tok = await v.put("sA", "v", "NAME", now=clock())
    clock.advance(8)
    await v.put("sA", "v", "NAME", now=clock())  # refresh-on-touch
    clock.advance(8)
    assert await v.resolve("sA", tok, now=clock()) == "v"
    await engine.dispose()


@pytest.mark.asyncio
async def test_sweep_removes_only_expired():
    clock = FakeClock()
    v, engine = await make_sqlite_vault()
    v.ttl_seconds = 10
    t_old = await v.put("sA", "old", "N", now=clock())
    clock.advance(5)
    t_new = await v.put("sA", "newer", "N", now=clock())
    clock.advance(6)
    removed = await v.sweep_expired(now=clock())
    assert removed >= 1
    assert await v.resolve("sA", t_old, now=clock()) is None
    assert await v.resolve("sA", t_new, now=clock()) == "newer"
    await engine.dispose()


@pytest.mark.asyncio
async def test_values_encrypted_at_rest():
    """Ciphertext in the DB must not contain the plaintext."""
    from sqlalchemy import text

    v, engine = await make_sqlite_vault(secret=b"k1")
    secret_value = "SUPER-PLAINTEXT-784"
    tok = await v.put("sA", secret_value, "AE_EMIRATES_ID")
    async with engine.connect() as conn:
        row = (await conn.execute(text("SELECT value_enc FROM fusion_vault_entries LIMIT 1"))).first()
    assert secret_value not in row[0]
    assert await v.resolve("sA", tok) == secret_value  # still decryptable with right key


@pytest.mark.asyncio
async def test_wrong_key_fails_closed_no_leak(tmp_path):
    """Store under key A, then open the SAME database with key B.

    The row is genuinely there (tokens are deterministic HMACs, unaffected by
    the Fernet key), so this exercises the real decrypt-with-wrong-key path:
    resolve must fail closed with None — never plaintext, never ciphertext.
    """
    from sqlalchemy import text

    db = tmp_path / "vault.sqlite"

    v1, e1 = await make_sqlite_vault(str(db), secret=b"right-key")
    tok = await v1.put("sA", "hush", "NAME")
    assert await v1.resolve("sA", tok) == "hush"  # key A can read it
    await e1.dispose()

    v2, e2 = await make_sqlite_vault(str(db), secret=b"wrong-key")
    async with e2.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT value_enc FROM fusion_vault_entries WHERE token = :t"),
                {"t": tok},
            )
        ).first()
    assert row is not None, "the entry must exist — otherwise this proves nothing"
    assert "hush" not in row[0]
    assert await v2.resolve("sA", tok) is None
    await e2.dispose()


@pytest.mark.asyncio
async def test_deterministic_token_matches_inmemory_vault():
    """Persistent and in-memory layers agree on token derivation (swap-safe)."""
    from gateway.vault import tokenize

    v, engine = await make_sqlite_vault()
    tok = await v.put("s", "784199012345673", "AE_EMIRATES_ID")
    assert tok == tokenize("784199012345673", "AE_EMIRATES_ID")
    await engine.dispose()

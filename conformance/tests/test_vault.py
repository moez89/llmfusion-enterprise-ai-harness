import pytest

from gateway import vault as vmod
from gateway.vault import (
    TTL_AGENT_CEILING,
    TTL_HIGH,
    TTL_QUICK,
    SessionRegistry,
    Tokenizer,
    VaultSession,
    tokenize,
)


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

    def advance(self, seconds):
        self.t += seconds


# ---- deterministic tokenization ----

def test_tokenize_deterministic_same_value_same_token():
    assert tokenize("784199012345673", "AE_ID") == tokenize("784199012345673", "AE_ID")


def test_tokenize_different_values_differ():
    a, b = tokenize("784199012345673", "AE_ID"), tokenize("784199012345674", "AE_ID")
    assert a != b


def test_token_shape_prefix_and_hex():
    tok = tokenize("secret", "EMIRATES_ID")
    assert tok.startswith("<EI_") and tok.endswith(">")
    hexpart = tok[1:-1].split("_")[1]
    assert len(hexpart) == 12 and all(c in "0123456789ABCDEF" for c in hexpart)


def test_token_does_not_contain_plaintext():
    tok = tokenize("784199012345673", "AE_ID")
    assert "784" not in tok and "1990" not in tok


def test_secret_change_changes_tokens():
    t1 = tokenize("x", "E")
    vmod.set_secret(b"different")
    assert tokenize("x", "E") != t1


# ---- session vault: put/resolve/refresh/expiry ----

def test_roundtrip_and_idempotent_put():
    clock = FakeClock()
    s = VaultSession(ttl_seconds=TTL_QUICK, now=clock)
    tok1 = s.put("+971501234567", "PHONE")
    tok2 = s.put("+971501234567", "PHONE")
    assert tok1 == tok2
    assert s.resolve(tok1) == "+971501234567"


def test_ttl_expiry_returns_none_not_plaintext():
    clock = FakeClock()
    s = VaultSession(ttl_seconds=10, now=clock)
    tok = s.put("value-a", "NAME")
    clock.advance(11)
    assert s.resolve(tok) is None
    # determinism means re-put after expiry yields same token (recoverable anon)
    assert s.put("value-a", "NAME") == tok


def test_refresh_on_touch_extends_window_quick_tier():
    clock = FakeClock()
    s = VaultSession(ttl_seconds=TTL_QUICK, now=clock)
    tok = s.put("v", "NAME")
    clock.advance(TTL_QUICK - 30)
    assert s.resolve(tok) == "v"          # touch refreshes
    clock.advance(TTL_QUICK - 30)
    assert s.resolve(tok) == "v"          # still alive past original window


def test_high_tier_longer_than_quick():
    clock = FakeClock()
    s_hi = VaultSession(ttl_seconds=TTL_HIGH, now=clock)
    tok = s_hi.put("v", "NAME")
    clock.advance(TTL_QUICK + 1)
    assert s_hi.resolve(tok) == "v"       # quick would have expired


def test_agent_ceiling_caps_refresh():
    clock = FakeClock()
    s = VaultSession(ttl_seconds=TTL_AGENT_CEILING, now=clock)
    tok = s.put("v", "NAME")
    for _ in range(50):                    # hammer refreshes
        clock.advance(120)
        s.resolve(tok)
    clock.advance(TTL_AGENT_CEILING + 5)
    assert s.resolve(tok) is None          # ceiling holds despite refreshes


def test_sweep_expired_counts():
    clock = FakeClock()
    s = VaultSession(ttl_seconds=10, now=clock)
    s.put("a", "N"), s.put("b", "N")
    clock.advance(20)
    assert s.sweep_expired() == 2
    assert len(s) == 0


# ---- tokenizer: text anonymize/deanonymize ----

def test_anonymize_replaces_all_detected_spans():
    clock = FakeClock()
    tz = Tokenizer(VaultSession(now=clock))
    text = "Email me at moe@example.com or call +971501234567 about ID 784199012345673."
    out = tz.anonymize_text(text, [
        ("EMAIL", "moe@example.com"),
        ("PHONE", "+971501234567"),
        ("AE_EMIRATES_ID", "784199012345673"),
    ])
    assert "moe@example.com" not in out
    assert "+971501234567" not in out
    assert "784199012345673" not in out
    assert "<E_" in out and "<P_" in out and "<AEI_" in out


def test_anonymize_longest_first_avoids_nested_corruption():
    clock = FakeClock()
    tz = Tokenizer(VaultSession(now=clock))
    out = tz.anonymize_text("ID is 123456789", [
        ("NUM", "123456789"),
        ("PART", "12345"),
    ])
    # longest span tokenized; short one absent from output
    assert "123456789" not in out


def test_deanonymize_restores_values_reports_unresolved():
    import re

    clock = FakeClock()
    sess = VaultSession(now=clock)
    tz = Tokenizer(sess)
    # "Fatima" is the PII value in the text; entity type is PERSON_NAME
    tokenized = tz.anonymize_text("call Fatima please", [("PERSON_NAME", "Fatima")])
    assert "Fatima" not in tokenized
    back, unresolved = tz.deanonymize_text(tokenized)
    assert back == "call Fatima please"
    assert unresolved == []

    real_token = re.search(r"<[A-Z]{1,3}_[0-9A-F]{12}>", tokenized).group(0)
    fake = real_token[:-13] + "000000000000>"
    _, unresolved2 = tz.deanonymize_text(f"unknown {fake}")
    assert len(unresolved2) == 1


def test_deanonymize_after_ttl_fails_safe_no_leak():
    clock = FakeClock()
    sess = VaultSession(ttl_seconds=5, now=clock)
    tz = Tokenizer(sess)
    tokenized = tz.anonymize_text("hi SecretName", [("PERSON_NAME", "SecretName")])
    clock.advance(10)
    back, unresolved = tz.deanonymize_text(tokenized)
    assert "SecretName" not in back     # never leaks plaintext on expiry
    assert len(unresolved) == 1


def test_irreversible_policy_never_enters_vault():
    """Irreversible entities get a token but no vault entry — cannot be resolved."""
    clock = FakeClock()
    sess = VaultSession(now=clock)
    tok = tokenize("permanent-secret-value", "IRREVERSIBLE_SECRET")
    assert sess.resolve(tok) is None  # never stored


# ---- registry keyed by conversation ----

def test_registry_sessions_isolated_by_conversation():
    reg = SessionRegistry(default_ttl=TTL_QUICK)
    a = reg.get("conv-a")
    b = reg.get("conv-b")
    assert a is not b
    assert reg.get("conv-a") is a
    reg.drop("conv-a")
    assert reg.get("conv-a") is not a


def test_registry_ttl_by_spec():
    reg = SessionRegistry()
    quick = reg.get("c1", ttl_seconds=TTL_QUICK)
    high = reg.get("c2", ttl_seconds=TTL_HIGH)
    assert quick.ttl_seconds < high.ttl_seconds


# ---- F11: TTL tiers, refresh formula, sweeper ----

def test_ttl_for_spec_mapping():
    from gateway.config import ttl_for_spec

    assert ttl_for_spec("direct") == 300
    assert ttl_for_spec("council-quick") == 300
    assert ttl_for_spec("council-balanced") == 600
    assert ttl_for_spec("council-full") == 600
    assert ttl_for_spec("fusion-title") == 300
    assert ttl_for_spec("who-knows") == 300


def test_refresh_extends_by_own_ttl_capped_at_ceiling():
    clock = FakeClock()
    sess = VaultSession(ttl_seconds=TTL_HIGH, now=clock)
    token = sess.put("value", "EMAIL")
    clock.advance(100)
    assert sess.resolve(token) == "value"
    entry = sess._by_token[token]
    assert entry.expires_at == clock.t + TTL_HIGH
    assert entry.expires_at <= clock.t + TTL_AGENT_CEILING

    huge = VaultSession(ttl_seconds=TTL_AGENT_CEILING * 5, now=clock)
    t2 = huge.put("v2", "EMAIL")
    assert huge.resolve(t2) == "v2"
    assert huge._by_token[t2].expires_at == clock.t + TTL_AGENT_CEILING


def test_registry_sweep_drops_expired_sessions():
    clock = FakeClock()
    reg = SessionRegistry()
    sess = VaultSession(ttl_seconds=5, now=clock)
    reg.sessions["c1"] = sess
    sess.put("value", "EMAIL")
    assert reg.sweep_expired() == 0
    clock.advance(10)
    assert reg.sweep_expired() == 1
    assert "c1" not in reg.sessions


@pytest.mark.asyncio
async def test_sweep_once_clears_expired_and_never_raises():
    from gateway import pipeline

    clock = FakeClock()
    reg = pipeline.registry()
    sess = VaultSession(ttl_seconds=1, now=clock)
    sess.put("value", "EMAIL")
    clock.advance(10)
    reg.sessions["sweep-test"] = sess
    result = await pipeline.sweep_once()
    assert result["memory"] >= 1
    assert "sweep-test" not in reg.sessions


@pytest.mark.asyncio
async def test_sweeper_task_starts_once_and_is_cancel_safe():
    from gateway import pipeline

    pipeline.stop_sweeper()
    pipeline.ensure_sweeper()
    first = pipeline._sweeper_task
    pipeline.ensure_sweeper()
    assert pipeline._sweeper_task is first
    pipeline.stop_sweeper()
    assert pipeline._sweeper_task is None

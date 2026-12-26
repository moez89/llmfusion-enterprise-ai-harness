"""Council-spec tests. run_full_council is mocked — no live model spend."""

import asyncio

import pytest

from gateway import vault as vmod
from gateway.audit import reset_default
from gateway.council_runner import build_council_query, last_user_text, models_for_spec


AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_c"}


@pytest.fixture(autouse=True)
def isolate():
    old = vmod._SECRET
    vmod.set_secret(b"test-secret")
    reset_default()
    yield
    vmod.set_secret(old)
    reset_default()


def test_tier_sizes_are_strictly_increasing():
    q = models_for_spec("council-quick")
    b = models_for_spec("council-balanced")
    f = models_for_spec("council-full")
    assert len(q) == 2
    assert len(b) == 4
    assert len(f) >= len(b)
    assert q == b[:2]


def test_last_user_text_skips_system():
    msgs = [
        {"role": "system", "content": "be helpful"},
        {"role": "user", "content": "first"},
        {"role": "assistant", "content": "ok"},
        {"role": "user", "content": "second"},
    ]
    assert last_user_text(msgs) == "second"


@pytest.mark.asyncio
async def test_council_quick_uses_tokenized_query(client, monkeypatch):
    seen = {}

    async def fake(user_query, council_models=None, chairman_model=None, **kw):
        seen["query"] = user_query
        seen["n"] = len(council_models or [])
        return [], [], {"model": "chair", "response": "The ID token was discussed."}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", fake)

    def luhn(payload):
        total = 0
        for i, ch in enumerate(reversed(payload)):
            d = int(ch)
            if i % 2 == 0:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        return payload + str((10 - total % 10) % 10)

    eid = luhn("78419901234567")
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "council-quick",
            "messages": [{"role": "user", "content": f"Review Emirates ID {eid}"}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    assert r.json()["choices"][0]["message"]["content"] == "The ID token was discussed."
    assert eid not in seen["query"]
    assert seen["n"] == 2
    assert "<AEI_" in seen["query"] or "784" not in seen["query"]


@pytest.mark.asyncio
async def test_council_stream_emits_done(client, monkeypatch):
    async def fake(user_query, council_models=None, chairman_model=None, **kw):
        return [], [], {"model": "chair", "response": "streamed synthesis"}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", fake)
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "council-balanced",
            "messages": [{"role": "user", "content": "hello council"}],
            "stream": True,
        },
    )
    assert r.status_code == 200
    assert "streamed synthesis" in r.text
    assert "data: [DONE]" in r.text


@pytest.mark.asyncio
async def test_council_heartbeat_during_slow_run(monkeypatch):
    from gateway.council_runner import council_events

    async def slow(user_query, council_models=None, chairman_model=None, **kw):
        await asyncio.sleep(0.08)
        return [], [], {"model": "c", "response": "late"}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", slow)
    kinds = []
    async for kind, _payload in council_events(
        "council-quick", [{"role": "user", "content": "hi"}], heartbeat_s=0.03
    ):
        kinds.append(kind)
    assert "heartbeat" in kinds
    assert kinds[-1] == "result"


def test_build_council_query_single_turn_is_bare_question():
    msgs = [
        {"role": "system", "content": "be helpful"},
        {"role": "user", "content": "only question"},
    ]
    assert build_council_query(msgs) == "only question"


def test_build_council_query_keeps_prior_turns():
    msgs = [
        {"role": "system", "content": "be helpful"},
        {"role": "user", "content": "what is the capital of France"},
        {"role": "assistant", "content": "Paris."},
        {"role": "user", "content": "and its population"},
    ]
    q = build_council_query(msgs)
    assert "what is the capital of France" in q
    assert "User: what is the capital of France" in q
    assert "Assistant: Paris." in q
    assert q.rstrip().endswith("and its population")
    # system turns are instructions, not history
    assert "be helpful" not in q


@pytest.mark.asyncio
async def test_council_multi_turn_reaches_engine(client, monkeypatch):
    seen = {}

    async def fake(user_query, council_models=None, chairman_model=None, **kw):
        seen["query"] = user_query
        return [], [], {"model": "chair", "response": "ok"}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", fake)
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "council-quick",
            "messages": [
                {"role": "user", "content": "we discussed migrating to Postgres"},
                {"role": "assistant", "content": "yes, with pgbouncer"},
                {"role": "user", "content": "what about connection limits"},
            ],
            "stream": False,
        },
    )
    assert r.status_code == 200
    assert "migrating to Postgres" in seen["query"]
    assert "pgbouncer" in seen["query"]
    assert seen["query"].rstrip().endswith("what about connection limits")


@pytest.mark.asyncio
async def test_council_byok_key_reaches_call_layer(monkeypatch):
    from backend.call_context import get_api_key_override

    seen = {}

    async def fake(user_query, council_models=None, chairman_model=None, **kw):
        # The llm_client reads the key from this seam on every provider call.
        seen["key"] = get_api_key_override()
        return [], [], {"model": "chair", "response": "ok"}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", fake)

    from gateway import council_runner

    text, _usage = await council_runner.run_council_spec(
        "council-quick",
        [{"role": "user", "content": "hi"}],
        api_key="sk-or-org-byok",
    )
    assert text == "ok"
    assert seen["key"] == "sk-or-org-byok"


@pytest.mark.asyncio
async def test_council_platform_key_leaves_override_unset(monkeypatch):
    from backend.call_context import get_api_key_override

    seen = {}

    async def fake(user_query, council_models=None, chairman_model=None, **kw):
        seen["key"] = get_api_key_override()
        return [], [], {"model": "chair", "response": "ok"}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", fake)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-platform")

    from gateway import council_runner

    await council_runner.run_council_spec(
        "council-quick", [{"role": "user", "content": "hi"}], api_key="sk-platform",
    )
    assert seen["key"] is None


@pytest.mark.asyncio
async def test_council_failure_is_502(client, monkeypatch):
    async def boom(user_query, council_models=None, chairman_model=None, **kw):
        return [], [], {"model": "error", "response": "All models failed to respond. Please try again."}, {}

    monkeypatch.setattr("gateway.council_runner.run_full_council", boom)
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "council-full",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": False,
        },
    )
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "council_error"

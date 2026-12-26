"""Per-provider 429 circuit breaker (TODO.md #63 follow-up).

After a direct provider exhausts retries on 429, skip it for 60s and go
straight to the next route (OpenRouter backstop is never skipped).
"""

import httpx
import pytest

from backend.config import DEFAULT_LLM_PROVIDER, MODEL_PROVIDER_OVERRIDES
from backend.llm_client import (
    _CIRCUIT_COOL_OFF_S,
    _maybe_trip_circuit,
    circuit_is_open,
    reset_circuits,
    resolve_route_chain,
    trip_circuit,
)


@pytest.fixture(autouse=True)
def _clean_circuits():
    reset_circuits()
    yield
    reset_circuits()


def test_trip_opens_and_expires():
    trip_circuit("openai", now=100.0)
    assert circuit_is_open("openai", now=100.0)
    assert circuit_is_open("openai", now=100.0 + _CIRCUIT_COOL_OFF_S - 0.01)
    assert not circuit_is_open("openai", now=100.0 + _CIRCUIT_COOL_OFF_S)


def test_openrouter_backstop_never_trips():
    trip_circuit(DEFAULT_LLM_PROVIDER.name, now=100.0)
    assert not circuit_is_open(DEFAULT_LLM_PROVIDER.name, now=100.0)


def test_maybe_trip_only_on_429():
    req = httpx.Request("POST", "https://example.invalid")
    resp_429 = httpx.Response(429, request=req)
    resp_500 = httpx.Response(500, request=req)
    _maybe_trip_circuit("openai", httpx.HTTPStatusError("limited", request=req, response=resp_429), now=1.0)
    assert circuit_is_open("openai", now=1.0)
    reset_circuits()
    _maybe_trip_circuit("openai", httpx.HTTPStatusError("boom", request=req, response=resp_500), now=1.0)
    assert not circuit_is_open("openai", now=1.0)


def test_open_circuit_skips_direct_route(monkeypatch):
    if not MODEL_PROVIDER_OVERRIDES:
        pytest.skip("no direct-provider overrides configured")
    model, route = next(iter(MODEL_PROVIDER_OVERRIDES.items()))
    monkeypatch.setattr("backend.llm_client._route_has_key", lambda r: True)
    monkeypatch.setattr("backend.llm_client.get_api_key_override", lambda: None)
    chain_before = resolve_route_chain(model)
    assert any(r.provider.name == route.provider.name for r in chain_before)

    trip_circuit(route.provider.name)
    chain_after = resolve_route_chain(model)
    assert all(r.provider.name != route.provider.name for r in chain_after)
    assert chain_after[-1].provider.name == DEFAULT_LLM_PROVIDER.name

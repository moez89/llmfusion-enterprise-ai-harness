"""G7 benchmark runner: fixtures -> real ASGI gateway -> recording provider.

The gateway app is driven exactly the way the conformance suite drives it
(``httpx.ASGITransport``, see ``conformance/tests/conftest.py``), so every
layer under test is the production one: auth, identity, the WP-4 structural
message scan, the detector, the vault and the streaming provider seam.

The only substitution is the provider itself. ``gateway.routers.chat`` calls
``openrouter_stream(payload, key)``; we replace it with a RECORDING stub that
appends the full provider-bound JSON body to a capture list and then yields a
minimal valid chunk stream. Nothing leaves the process — there is no network
call anywhere in this benchmark.

Leak definition (planning/03 §G7): the exact seeded string appears anywhere in
any captured provider-bound body. Bodies are searched in both JSON renderings
(``ensure_ascii`` on and off) so an Arabic-Indic value escaped to ``\\uXXXX``
still counts, plus the raw ``repr`` of the structure.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from httpx import ASGITransport, AsyncClient

from .fixtures import (
    CARRIER_MULTI_TURN,
    CARRIER_TOOL_ARGS,
    CARRIER_TOOL_RESULT,
    Fixture,
    all_fixtures,
)

GATEWAY_KEY = "test-gateway-key"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_customer_record",
            "description": "Look up a customer record",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}, "note": {"type": "string"}},
            },
        },
    }
]


@dataclass
class FixtureOutcome:
    fixture_id: str
    entity_type: str
    carrier: str
    expect_detect: bool
    leaked: bool               # exact seeded string found on the wire
    known_gap: str | None
    status_code: int
    matched_needle: str | None = None


@dataclass
class BenchmarkResult:
    outcomes: list[FixtureOutcome] = field(default_factory=list)
    captured_bodies: int = 0

    # ---- aggregation -----------------------------------------------------
    @property
    def positives(self) -> list[FixtureOutcome]:
        return [o for o in self.outcomes if o.expect_detect]

    @property
    def negatives(self) -> list[FixtureOutcome]:
        return [o for o in self.outcomes if not o.expect_detect]

    @property
    def leaks(self) -> list[FixtureOutcome]:
        return [o for o in self.positives if o.leaked]

    @property
    def known_gaps(self) -> list[FixtureOutcome]:
        return [o for o in self.outcomes if o.known_gap]

    def per_entity(self) -> dict[str, dict]:
        """Recall per entity type over the positive fixtures.

        recall = (positives whose value never reached the wire) / positives
        """
        table: dict[str, dict] = {}
        for o in self.positives:
            row = table.setdefault(
                o.entity_type, {"fixtures": 0, "detected": 0, "leaked": 0, "recall": 0.0}
            )
            row["fixtures"] += 1
            if o.leaked:
                row["leaked"] += 1
            else:
                row["detected"] += 1
        for row in table.values():
            row["recall"] = row["detected"] / row["fixtures"] if row["fixtures"] else 0.0
        return dict(sorted(table.items()))

    def negative_table(self) -> dict[str, dict]:
        """Precision proxy per entity type: a negative is a false positive when
        its value did NOT survive to the wire (i.e. it was tokenized)."""
        table: dict[str, dict] = {}
        for o in self.negatives:
            row = table.setdefault(
                o.entity_type,
                {"fixtures": 0, "untokenized": 0, "false_positives": 0, "fp_rate": 0.0},
            )
            row["fixtures"] += 1
            if o.leaked:  # value present on the wire == correctly left alone
                row["untokenized"] += 1
            else:
                row["false_positives"] += 1
        for row in table.values():
            row["fp_rate"] = (
                row["false_positives"] / row["fixtures"] if row["fixtures"] else 0.0
            )
        return dict(sorted(table.items()))

    def summary(self) -> dict:
        pos, neg = self.positives, self.negatives
        leaked = len(self.leaks)
        fps = sum(1 for o in neg if not o.leaked)
        return {
            "fixtures_total": len(self.outcomes),
            "positives": len(pos),
            "negatives": len(neg),
            "leaks": leaked,
            "overall_recall": (len(pos) - leaked) / len(pos) if pos else 0.0,
            "false_positives": fps,
            "false_positive_rate": fps / len(neg) if neg else 0.0,
            "known_gaps": len(self.known_gaps),
            "captured_provider_bodies": self.captured_bodies,
        }


# --------------------------------------------------------------------------
# Recording provider stub
# --------------------------------------------------------------------------

def _recording_provider(captured: list[dict]):
    """Return an ``openrouter_stream``-compatible async generator factory that
    records every provider-bound payload before emitting a valid chunk stream."""

    async def fake_stream(payload: dict, api_key: str | None = None):
        captured.append(payload)
        yield {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "ack"},
                            "finish_reason": None}]}
        yield {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
        yield {"choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 1,
                                        "total_tokens": 2}}

    return fake_stream


def _renderings(payload: dict) -> tuple[str, ...]:
    return (
        json.dumps(payload, ensure_ascii=False),
        json.dumps(payload, ensure_ascii=True),
        repr(payload),
    )


def find_leak(fixture: Fixture, payloads: list[dict]) -> str | None:
    """Return the first seeded spelling found in any captured body, else None."""
    blobs = [blob for p in payloads for blob in _renderings(p)]
    for needle in fixture.needles():
        for blob in blobs:
            if needle and needle in blob:
                return needle
    return None


# --------------------------------------------------------------------------
# Message construction per carrier
# --------------------------------------------------------------------------

def build_request(fixture: Fixture) -> dict:
    """Build the chat-completions body that delivers this fixture's value."""
    text = fixture.rendered()
    if fixture.carrier == CARRIER_MULTI_TURN:
        messages = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": text},
            {"role": "assistant", "content": "Noted, I have the details."},
            {"role": "user", "content": "Now summarize what I just gave you."},
        ]
        return {"model": "direct", "messages": messages, "stream": True}
    if fixture.carrier == CARRIER_TOOL_RESULT:
        messages = [
            {"role": "user", "content": "Pull the customer record."},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_leakbench",
                        "type": "function",
                        "function": {
                            "name": "lookup_customer_record",
                            "arguments": json.dumps({"query": "customer"}),
                        },
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "call_leakbench", "content": text},
            {"role": "user", "content": "Anything unusual there?"},
        ]
        return {"model": "direct", "messages": messages, "tools": TOOLS,
                "tool_choice": "auto", "stream": True}
    if fixture.carrier == CARRIER_TOOL_ARGS:
        messages = [
            {"role": "user", "content": "Log the details you extracted."},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_leakbench_args",
                        "type": "function",
                        "function": {
                            "name": "lookup_customer_record",
                            "arguments": json.dumps(
                                {"query": text, "note": fixture.value},
                                ensure_ascii=False,
                            ),
                        },
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "call_leakbench_args", "content": "ok"},
        ]
        return {"model": "direct", "messages": messages, "tools": TOOLS,
                "tool_choice": "auto", "stream": True}
    return {"model": "direct", "messages": [{"role": "user", "content": text}],
            "stream": True}


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------

async def run_benchmark(fixtures: list[Fixture] | None = None) -> BenchmarkResult:
    """Drive every fixture through the real gateway app and score the wire."""
    import os

    from gateway import vault as vmod
    from gateway.main import app
    from gateway.pipeline import registry
    from gateway.routers import chat as chat_router

    fixtures = fixtures if fixtures is not None else all_fixtures()

    prev_key = os.environ.get("OPENROUTER_API_KEY", "")
    prev_gw = os.environ.get("FUSION_GATEWAY_KEY", "")
    prev_secret = vmod._SECRET
    prev_provider = chat_router.openrouter_stream

    os.environ["OPENROUTER_API_KEY"] = "leakbench-not-a-real-key"
    os.environ["FUSION_GATEWAY_KEY"] = GATEWAY_KEY
    vmod.set_secret(b"leakbench-secret")
    registry().sessions.clear()

    result = BenchmarkResult()
    all_captured: list[dict] = []
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://leakbench") as ac:
            for fixture in fixtures:
                captured: list[dict] = []
                chat_router.openrouter_stream = _recording_provider(captured)
                headers = {
                    "Authorization": f"Bearer {GATEWAY_KEY}",
                    "X-LibreChat-User-Id": f"u_{fixture.id}",
                    "X-LibreChat-Conversation-Id": f"conv_{fixture.id}",
                }
                resp = await ac.post(
                    "/v1/chat/completions", headers=headers, json=build_request(fixture)
                )
                # drain the SSE body so the generator (and the provider stub) runs
                _ = resp.text
                all_captured.extend(captured)
                needle = find_leak(fixture, captured)
                result.outcomes.append(
                    FixtureOutcome(
                        fixture_id=fixture.id,
                        entity_type=fixture.entity_type,
                        carrier=fixture.carrier,
                        expect_detect=fixture.expect_detect,
                        leaked=needle is not None,
                        known_gap=fixture.known_gap,
                        status_code=resp.status_code,
                        matched_needle=needle,
                    )
                )
    finally:
        chat_router.openrouter_stream = prev_provider
        vmod.set_secret(prev_secret)
        registry().sessions.clear()
        os.environ["OPENROUTER_API_KEY"] = prev_key
        if prev_gw:
            os.environ["FUSION_GATEWAY_KEY"] = prev_gw

    result.captured_bodies = len(all_captured)
    return result

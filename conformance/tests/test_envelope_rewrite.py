import json

import pytest

from gateway.envelope import (
    CompletedToolCall,
    EnvelopeError,
    identity_rewriter,
    normalize_chunk,
    rewrite_call_arguments,
)


def call(args: str, index: int = 0, id: str = "c1", name: str = "t_mcp_s") -> CompletedToolCall:
    return CompletedToolCall(index=index, id=id, name=name, arguments=args)


def test_identity_rewriter_preserves_everything():
    args = '{"q":"Emirates ID 784-1990-1234567-1","n":3,"flag":true,"x":null}'
    out = rewrite_call_arguments(call(args), identity_rewriter)
    assert out.arguments == json.dumps(json.loads(args), separators=(",", ":"))


def test_nested_string_values_all_rewritten():
    def sub(v: str) -> str:
        return v.replace("784", "TOK")

    args = '{"a":{"b":"id 784"},"c":["784", {"d":"x784y"}]}'
    out = rewrite_call_arguments(call(args), sub)
    parsed = json.loads(out.arguments)
    assert parsed["a"]["b"] == "id TOK"
    assert parsed["c"][0] == "TOK"
    assert parsed["c"][1]["d"] == "xTOKy"


def test_non_string_types_untouched_and_keys_untouched():
    seen: list[str] = []

    def spy(v: str) -> str:
        seen.append(v)
        return v

    args = '{"num_str":"5","n":5,"b":false,"z":null,"arr":[1.5]}'
    rewrite_call_arguments(call(args), spy)
    assert sorted(seen) == ["5"]
    out = json.loads(rewrite_call_arguments(call(args), spy).arguments)
    assert out == {"num_str": "5", "n": 5, "b": False, "z": None, "arr": [1.5]}
    assert '"n"' in rewrite_call_arguments(call(args), spy).arguments  # keys not rewritten


def test_unicode_arabic_preserved_not_escaped():
    args = '{"name":"محيي الدين","digits":"٧٨٤"}'
    out = rewrite_call_arguments(call(args), identity_rewriter)
    assert "محيي الدين" in out.arguments
    assert "٧٨٤" in out.arguments
    assert "\\u" not in out.arguments


def test_inv1_output_still_string_parsing_to_object():
    out = rewrite_call_arguments(call('{"a":1}'), lambda v: v + "!")
    assert isinstance(out.arguments, str)
    assert isinstance(json.loads(out.arguments), dict)


def test_inv4_name_byte_identical_hostile_shapes():
    for hostile in ["search_mcp_gmail", "a.b_mcp_c", "x_mcp_y_mcp_z", "t" * 70 + "_mcp_s", "أدوات_mcp_بريد"]:
        out = rewrite_call_arguments(call("{}", name=hostile), identity_rewriter)
        assert out.name == hostile
        assert out.id == "c1"  # INV-3 byte-exact id too


def test_roundtrip_token_lookup_survives_reserialization():
    # LibreChat re-serializes normalized JSON between turns (INV-11): compact ->
    # with spaces -> compact again; token-lookup rewriting must still resolve.
    original = '{"note": "call me at SECRETTOKEN tomorrow"}'

    def deanon(v: str) -> str:
        return v.replace("SECRETTOKEN", "+971501234567")

    once = json.loads(rewrite_call_arguments(call(original), deanon).arguments)
    reserialized = json.dumps(once)  # different spacing/escapes than ours
    twice = json.loads(rewrite_call_arguments(call(reserialized), identity_rewriter).arguments)
    assert once == twice
    assert once["note"] == "call me at +971501234567 tomorrow"


# ---- G3 normalizer regression shapes ----

def test_r1_missing_index_gets_injected():
    chunk = {
        "choices": [
            {"index": 0, "delta": {"tool_calls": [{"id": "c9", "type": "function",
             "function": {"name": "n", "arguments": "{}"}}]}, "finish_reason": None}
        ]
    }
    fixed = normalize_chunk(chunk)["choices"][0]
    tc = fixed["delta"]["tool_calls"][0]
    assert isinstance(tc["index"], int)


def test_r2_object_arguments_normalized_to_string():
    chunk = {
        "choices": [
            {"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "c9", "type": "function",
             "function": {"name": "n", "arguments": {"q": "x"}}}]}, "finish_reason": None}
        ]
    }
    fixed = normalize_chunk(chunk)["choices"][0]
    args = fixed["delta"]["tool_calls"][0]["function"]["arguments"]
    assert isinstance(args, str)
    assert json.loads(args) == {"q": "x"}


def test_r3_message_tool_calls_recovered_onto_delta():
    chunk = {
        "choices": [
            {"message": {"content": "", "tool_calls": [{"id": "c9", "type": "function",
             "function": {"name": "n", "arguments": "{}"}}]}}
        ]
    }
    fixed = normalize_chunk(chunk)["choices"][0]
    assert fixed["delta"]["tool_calls"][0]["id"] == "c9"
    assert "tool_calls" not in fixed["message"]


def test_r3_both_sides_raises_envelope_error():
    chunk = {
        "choices": [
            {"delta": {"tool_calls": [{"index": 0, "id": "a", "type": "function",
             "function": {"name": "n", "arguments": "{}"}}]},
             "message": {"tool_calls": [{"id": "b", "type": "function",
             "function": {"name": "m", "arguments": "{}"}}]}}
        ]
    }
    with pytest.raises(EnvelopeError):
        normalize_chunk(chunk)


# ---- WP-4: cross-chunk index state + O(n) validity ----

def test_next_index_persists_across_chunks_for_indexless_calls():
    state = {}
    chunks = [
        {"choices": [{"delta": {"tool_calls": [{"id": "c1", "type": "function",
          "function": {"name": "a", "arguments": "{}"}}]}}]},
        {"choices": [{"delta": {"tool_calls": [{"id": "c2", "type": "function",
          "function": {"name": "b", "arguments": "{}"}}]}}]},
    ]
    got = [normalize_chunk(c, state)["choices"][0]["delta"]["tool_calls"][0]["index"] for c in chunks]
    assert got == [0, 1]


def test_indexless_continuation_fragment_stays_on_open_call():
    state = {}
    opener = {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "type": "function",
              "function": {"name": "a", "arguments": '{"q":'}}]}}]}
    cont = {"choices": [{"delta": {"tool_calls": [{"function": {"arguments": '"x"}'}}]}}]}
    normalize_chunk(opener, state)
    tc = normalize_chunk(cont, state)["choices"][0]["delta"]["tool_calls"][0]
    assert tc["index"] == 0


def test_explicit_indexes_pass_through_untouched():
    state = {}
    chunk = {"choices": [{"delta": {"tool_calls": [
        {"index": 7, "id": "c7", "type": "function", "function": {"name": "a", "arguments": "{}"}}]}}]}
    tc = normalize_chunk(chunk, state)["choices"][0]["delta"]["tool_calls"][0]
    assert tc["index"] == 7


def test_calls_valid_evaluates_a_prepared_list():
    from gateway.envelope import ToolCallBuffer

    good = [CompletedToolCall(index=0, id="c", name="n", arguments='{"a":1}')]
    bad = [CompletedToolCall(index=0, id="", name="n", arguments='{"a":1}')]
    assert ToolCallBuffer.calls_valid(good)
    assert not ToolCallBuffer.calls_valid(bad)

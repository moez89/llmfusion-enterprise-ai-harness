import json

import pytest

from gateway.envelope import CompletedToolCall, ToolCallBuffer


def feed(buffer: ToolCallBuffer, fragments: list[dict]) -> None:
    for f in fragments:
        buffer.add_fragment(f)


def test_whole_call_in_one_chunk():
    b = ToolCallBuffer()
    feed(
        b,
        [
            {
                "index": 0,
                "id": "call_a",
                "type": "function",
                "function": {"name": "search_mcp_gmail", "arguments": '{"q":"x"}'},
            }
        ],
    )
    done = b.completed()
    assert len(done) == 1
    assert done[0] == CompletedToolCall(index=0, id="call_a", name="search_mcp_gmail", arguments='{"q":"x"}')


def test_fragment_splits_merge_concatenation():
    b = ToolCallBuffer()
    feed(
        b,
        [
            {"index": 0, "id": "call_a", "type": "function", "function": {"name": "t_mcp_s", "arguments": ""}},
            {"index": 0, "function": {"arguments": "{\"a\":"}},
            {"index": 0, "function": {"arguments": "\"va"}},
            {"index": 0, "function": {"arguments": "lue\"}"}},
        ],
    )
    (call,) = b.completed()
    assert call.arguments == '{"a":"value"}'
    assert json.loads(call.arguments) == {"a": "value"}


def test_split_mid_escape_sequence():
    b = ToolCallBuffer()
    arg = '{"s":"line\\nbreak"}'  # contains a JSON escape \n
    half = len(arg) // 2
    feed(
        b,
        [
            {"index": 0, "id": "c1", "type": "function", "function": {"name": "n", "arguments": arg[:half]}},
            {"index": 0, "function": {"arguments": arg[half:]}},
        ],
    )
    (call,) = b.completed()
    assert json.loads(call.arguments) == {"s": "line\nbreak"}


def test_parallel_multi_call_interleaved_ordered_by_index():
    b = ToolCallBuffer()
    feed(
        b,
        [
            {"index": 1, "id": "call_b", "type": "function", "function": {"name": "nb", "arguments": "{}"}},
            {"index": 0, "id": "call_a", "type": "function", "function": {"name": "na", "arguments": "{}"}},
            {"index": 1, "function": {"arguments": ""}},
        ],
    )
    done = b.completed()
    assert [c.index for c in done] == [0, 1]
    assert [c.id for c in done] == ["call_a", "call_b"]


def test_valid_false_when_arguments_do_not_parse_to_object():
    b = ToolCallBuffer()
    feed(
        b,
        [{"index": 0, "id": "c1", "type": "function", "function": {"name": "n", "arguments": "[1,2]"}}],
    )
    assert not b.valid()


def test_valid_true_for_clean_buffer():
    b = ToolCallBuffer()
    feed(b, [{"index": 0, "id": "c1", "type": "function", "function": {"name": "n", "arguments": '{"x":1}'}}])
    assert b.valid()


@pytest.mark.asyncio
async def test_one_byte_fragment_fuzz_always_merges():
    import random

    rng = random.Random(42)
    for _ in range(20):
        args = json.dumps({"k": "v" * rng.randint(1, 50), "n": rng.randint(0, 9)})
        b = ToolCallBuffer()
        pieces = [args[i : i + 1] for i in range(len(args))]
        feed(b, [{"index": 0, "id": "cf", "type": "function", "function": {"name": "f", "arguments": ""}}])
        for p in pieces:
            feed(b, [{"index": 0, "function": {"arguments": p}}])
        (call,) = b.completed()
        assert call.arguments == args
        assert b.valid()

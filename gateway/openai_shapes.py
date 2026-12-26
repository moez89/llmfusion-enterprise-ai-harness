import time
import uuid


def completion_id() -> str:
    return "chatcmpl-" + uuid.uuid4().hex[:24]


def non_stream_completion(model: str, content: str, tool_calls: list | None = None) -> dict:
    message: dict = {"role": "assistant", "content": content}
    finish_reason = "stop"
    if tool_calls:
        # INV-1/3/4: forwarded exactly as rewritten — ids/names/args untouched here.
        message["tool_calls"] = tool_calls
        finish_reason = "tool_calls"
    return {
        "id": completion_id(),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": message,
                "finish_reason": finish_reason,
            }
        ],
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "prompt_tokens_details": {"cached_tokens": 0},
            "completion_tokens_details": {"reasoning_tokens": 0},
        },
    }

import base64

import pytest

from gateway.identity import parse_identity


def test_plain_headers():
    ident = parse_identity(
        {
            "x-librechat-user-id": "u_123",
            "x-librechat-user-email": "moe@example.com",
            "x-librechat-user-role": "user",
            "x-librechat-conversation-id": "c_1",
            "x-librechat-message-id": "m_1",
        }
    )
    assert ident.user_id == "u_123"
    assert ident.email == "moe@example.com"
    assert ident.role == "user"
    assert ident.conversation_id == "c_1"
    assert ident.message_id == "m_1"


def test_b64_email():
    raw = "møez@example.com"
    encoded = "b64:" + base64.b64encode(raw.encode("utf-8")).decode("ascii")
    ident = parse_identity({"x-librechat-user-email": encoded, "x-librechat-user-id": "u_1"})
    assert ident.email == raw


def test_empty_string_is_absent():
    ident = parse_identity(
        {
            "x-librechat-user-id": "u_1",
            "x-librechat-conversation-id": "",
            "x-librechat-message-id": "",
        }
    )
    assert ident.conversation_id is None
    assert ident.message_id is None


def test_malformed_b64_is_treated_as_absent():
    """F21: a bad b64: header must never raise (it would 500 the request)."""
    ident = parse_identity({"x-librechat-user-id": "u_1", "x-librechat-user-email": "b64:!!not base64!!"})
    assert ident.email is None
    assert ident.user_id == "u_1"


@pytest.mark.asyncio
async def test_malformed_b64_header_still_returns_200(client):
    r = await client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": "Bearer test-gateway-key",
            "X-LibreChat-User-Id": "u_b64",
            "X-LibreChat-User-Email": "b64:%%%%",
        },
        json={"model": "direct", "messages": [{"role": "user", "content": "hi"}], "stream": False},
    )
    assert r.status_code == 200


def test_header_names_are_case_insensitive():
    ident = parse_identity({"X-LibreChat-User-Id": "u_9"})
    assert ident.user_id == "u_9"

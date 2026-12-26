import pytest


CHAT_URL = "/v1/chat/completions"
AUTH = {"Authorization": "Bearer test-gateway-key"}


@pytest.mark.asyncio
async def test_chat_rejects_missing_user(client):
    r = await client.post(
        CHAT_URL,
        headers=AUTH,
        json={"model": "direct", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


@pytest.mark.asyncio
async def test_chat_accepts_header_user(client):
    r = await client.post(
        CHAT_URL,
        headers={**AUTH, "X-LibreChat-User-Id": "u_1"},
        json={"model": "direct", "messages": [{"role": "user", "content": "hi"}], "stream": False},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["choices"][0]["message"]["role"] == "assistant"
    assert isinstance(body["choices"][0]["message"]["content"], str)


@pytest.mark.asyncio
async def test_chat_accepts_body_user_fallback(client):
    r = await client.post(
        CHAT_URL,
        headers=AUTH,
        json={
            "model": "direct",
            "user": "u_body",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": False,
        },
    )
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_unknown_model_is_not_found(client):
    r = await client.post(
        CHAT_URL,
        headers={**AUTH, "X-LibreChat-User-Id": "u_1"},
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}], "stream": False},
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "model_not_found"

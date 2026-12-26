import pytest

AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_1"}


class _FakeResponse:
    status_code = 200

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


@pytest.mark.asyncio
async def test_title_model_non_stream(client):
    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "fusion-title",
            "messages": [
                {
                    "role": "user",
                    "content": "Provide a concise, 5-word-or-less title for this conversation",
                }
            ],
            "reasoning_effort": "low",
            "tool_choice": "auto",
            "stream": False,
        },
    )
    assert r.status_code == 200
    assert r.json()["model"] == "fusion-title"
    # keyless deployment: the stub still answers titles
    assert r.json()["choices"][0]["message"]["content"].startswith("[fusion-stub] ok")


@pytest.mark.asyncio
async def test_title_uses_provider_when_key_configured(client, monkeypatch):
    """With a provider key present, fusion-title is a real capped completion and
    its text is de-anonymized like any other non-streaming response (F21)."""
    seen = {}

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            seen["payload"] = json
            seen["auth"] = (headers or {}).get("Authorization")
            # echo back the tokenized email so de-anonymization is observable
            token = ""
            for msg in json["messages"]:
                content = msg.get("content") or ""
                if "<" in content:
                    token = content[content.index("<"):content.index(">") + 1]
            return _FakeResponse({
                "choices": [{"message": {"content": f"Chat about {token}"}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
            })

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-platform-test")
    monkeypatch.setattr("gateway.routers.chat.httpx.AsyncClient", _FakeClient)

    r = await client.post(
        "/v1/chat/completions",
        headers=AUTH,
        json={
            "model": "fusion-title",
            "messages": [{"role": "user", "content": "Title this: moe@example.com"}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["model"] == "fusion-title"
    assert body["choices"][0]["message"]["content"] == "Chat about moe@example.com"
    assert seen["payload"]["max_tokens"] == 32
    assert seen["payload"]["stream"] is False
    assert "moe@example.com" not in str(seen["payload"]["messages"])
    assert seen["auth"] == "Bearer sk-platform-test"


@pytest.mark.asyncio
async def test_models_with_identity_headers(client):
    r = await client.get(
        "/v1/models",
        headers={
            "Authorization": "Bearer test-gateway-key",
            "X-LibreChat-User-Id": "u_1",
            "X-LibreChat-User-Email": "b64:bW9lekBleGFtcGxlLmNvbQ==",
        },
    )
    assert r.status_code == 200

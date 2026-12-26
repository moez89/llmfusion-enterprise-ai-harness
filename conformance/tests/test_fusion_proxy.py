"""Consumer proxy tests: /api/fusion/* with JWT-auth override.

The proxy calls the gateway IN-PROCESS (ASGI transport), so these exercise
the full anonymization pipeline with the consumer's identity forwarded as
LibreChat headers — without touching the network or a real database.
"""

import json

import httpx
import pytest
import pytest_asyncio

from backend.auth import get_current_user
from backend.main import app as backend_app


class FakeUser:
    id = "user-42"
    email = "moe@example.com"
    is_active = True


@pytest_asyncio.fixture
async def consumer_client():
    backend_app.dependency_overrides[get_current_user] = lambda: FakeUser()
    transport = httpx.ASGITransport(app=backend_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    backend_app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_fusion_models_via_consumer_auth(consumer_client):
    r = await consumer_client.get("/api/fusion/models")
    assert r.status_code == 200
    ids = [m["id"] for m in r.json()["data"]]
    assert "direct" in ids
    assert "council-quick" in ids


@pytest.mark.asyncio
async def test_fusion_chat_streams_and_tokenizes(consumer_client):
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
    r = await consumer_client.post(
        "/api/fusion/chat",
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"My ID is {eid}"}],
            "conversation_id": "conv-1",
        },
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    body = r.text
    assert "data:" in body
    # the raw Emirates ID must never appear in the proxied stream
    assert eid not in body


@pytest.mark.asyncio
async def test_fusion_requires_login(consumer_client):
    backend_app.dependency_overrides.clear()

    def deny():
        from fastapi import HTTPException

        raise HTTPException(401, "Not authenticated")

    backend_app.dependency_overrides[get_current_user] = deny
    r = await consumer_client.get("/api/fusion/models")
    assert r.status_code == 401

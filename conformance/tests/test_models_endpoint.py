import pytest


@pytest.mark.asyncio
async def test_models_requires_bearer(client):
    r = await client.get("/v1/models")
    assert r.status_code == 401
    body = r.json()
    assert "error" in body
    assert "message" in body["error"]


@pytest.mark.asyncio
async def test_models_lists_spec_ids(client):
    r = await client.get(
        "/v1/models",
        headers={"Authorization": "Bearer test-gateway-key"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "list"
    ids = {m["id"] for m in body["data"]}
    assert ids == {
        "direct",
        "council-quick",
        "council-balanced",
        "council-full",
        "fusion-title",
    }

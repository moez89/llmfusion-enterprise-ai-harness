"""Operator console page smoke test."""

import pytest


@pytest.mark.asyncio
async def test_fusion_admin_page_served(client):
    r = await client.get("/fusion-admin")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    body = r.text
    assert "Operator Console" in body
    assert "/v1/admin/audit/status" in body
    # page must escape operator-entered values
    assert "const esc = " in body

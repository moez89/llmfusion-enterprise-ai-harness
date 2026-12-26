"""F5/F17: fail-closed secret validation and admin surface separation."""

import httpx
import pytest

from gateway.config import require_secret, validate_secrets
from gateway.main import require_valid_secrets


@pytest.fixture
def no_dev_secrets(monkeypatch):
    monkeypatch.delenv("FUSION_ALLOW_DEV_SECRETS", raising=False)
    return monkeypatch


def test_dev_mode_reports_no_problems():
    assert validate_secrets() == []


def test_validate_secrets_reports_missing_keys(no_dev_secrets):
    no_dev_secrets.setenv("FUSION_GATEWAY_KEY", "")
    no_dev_secrets.delenv("FUSION_VAULT_KEY", raising=False)
    problems = validate_secrets()
    assert any("FUSION_GATEWAY_KEY" in p for p in problems)
    assert any("FUSION_VAULT_KEY" in p for p in problems)


def test_gateway_startup_raises_without_secrets(no_dev_secrets):
    no_dev_secrets.setenv("FUSION_GATEWAY_KEY", "")
    no_dev_secrets.delenv("FUSION_VAULT_KEY", raising=False)
    with pytest.raises(RuntimeError) as exc:
        require_valid_secrets()
    assert "FUSION_GATEWAY_KEY" in str(exc.value)


def test_gateway_startup_ok_when_configured(no_dev_secrets):
    no_dev_secrets.setenv("FUSION_GATEWAY_KEY", "real-key")
    no_dev_secrets.setenv("FUSION_VAULT_KEY", "real-vault-key")
    require_valid_secrets()


def test_require_secret_never_silently_falls_back(no_dev_secrets):
    no_dev_secrets.delenv("FUSION_VAULT_KEY", raising=False)
    with pytest.raises(RuntimeError):
        require_secret("FUSION_VAULT_KEY", b"dev-default")
    no_dev_secrets.setenv("FUSION_ALLOW_DEV_SECRETS", "1")
    assert require_secret("FUSION_VAULT_KEY", b"dev-default") == b"dev-default"


@pytest.mark.asyncio
async def test_consumer_app_does_not_expose_raw_gateway_admin():
    """F17: /v1/admin/* is unmounted on the consumer service; operators use the
    session-gated /api/fusion/admin/* proxy instead."""
    from backend.main import app as backend_app

    transport = httpx.ASGITransport(app=backend_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        for path in ("/v1/admin/audit/status", "/v1/admin/orgs", "/v1/admin/vault/stats"):
            r = await c.get(path, headers={"Authorization": "Bearer test-gateway-key"})
            assert r.status_code == 404, path
        # the chat/models surface stays mounted
        assert (await c.get("/v1/models", headers={"Authorization": "Bearer test-gateway-key"})).status_code == 200

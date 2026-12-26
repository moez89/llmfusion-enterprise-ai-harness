import hmac
import logging
from dataclasses import dataclass
from typing import Optional

from fastapi import Header

from .errors import GatewayError

logger = logging.getLogger("fusion.gateway")

DEFAULT_ORG = "default"


@dataclass(frozen=True)
class AuthContext:
    """Which org the bearer token proved. `is_deployment_key` marks the
    operator/master credential, which always acts as the default org."""

    org_id: str
    is_deployment_key: bool


def _deployment_key() -> str:
    # Read at request time (not import time) so the key can come from the
    # hosting app's env regardless of import order — e.g. mounted into
    # backend.main on Railway.
    import os

    key = os.getenv("FUSION_GATEWAY_KEY", "")
    if not key:
        raise GatewayError(500, "gateway key not configured", "server_error", "config")
    return key


def _bearer(authorization: Optional[str]) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise GatewayError(401, "Missing bearer token", "auth_error", "unauthorized")
    return authorization.removeprefix("Bearer ").strip()


def require_gateway_key(authorization: Optional[str] = Header(default=None)) -> None:
    """Deployment (operator) key ONLY — org keys never reach admin surfaces."""
    key = _deployment_key()
    token = _bearer(authorization)
    if not hmac.compare_digest(token.encode(), key.encode()):
        raise GatewayError(401, "Invalid bearer token", "auth_error", "unauthorized")


async def resolve_org(authorization: Optional[str] = Header(default=None)) -> AuthContext:
    """Authenticate a data-plane request and derive the org from the key itself."""
    key = _deployment_key()
    token = _bearer(authorization)
    if hmac.compare_digest(token.encode(), key.encode()):
        return AuthContext(DEFAULT_ORG, True)

    from .org_store import get_store
    from .persist import _ensure, persist_enabled

    if not persist_enabled():
        raise GatewayError(401, "Invalid bearer token", "auth_error", "unauthorized")
    try:
        vault = await _ensure()
        store = await get_store(vault.engine)
        row = await store.org_by_key(token)
    except Exception:
        logger.exception("org key lookup failed — refusing request")
        raise GatewayError(503, "org registry unavailable", "server_error", "org_store_down")
    if row is None:
        raise GatewayError(401, "Invalid bearer token", "auth_error", "unauthorized")
    if not row.enabled:
        raise GatewayError(403, "organization disabled", "auth_error", "org_disabled")
    return AuthContext(row.org_id, False)

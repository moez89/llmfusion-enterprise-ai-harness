import os

FUSION_GATEWAY_KEY = os.getenv("FUSION_GATEWAY_KEY", "")

SPEC_MODEL_IDS = (
    "direct",
    "council-quick",
    "council-balanced",
    "council-full",
    "fusion-title",
)

# Dev secrets (vault HMAC / Fernet fallbacks) are only permitted when this is
# set — tests and local stacks opt in, production must not.
DEV_SECRET_HMAC = b"fusion-dev-secret-do-not-use-in-prod"
DEV_SECRET_FERNET = b"dev-not-for-prod"

# Vault TTL tiers per planning/02 §8: quick specs 5 min, heavier specs 10 min,
# agent-loop refresh ceiling 60 min (gateway/vault.TTL_AGENT_CEILING).
TTL_BY_SPEC = {
    "direct": 300,
    "council-quick": 300,
    "council-balanced": 600,
    "council-full": 600,
    "fusion-title": 300,
}


def ttl_for_spec(model: str) -> int:
    return TTL_BY_SPEC.get(model or "", 300)


def allow_dev_secrets() -> bool:
    return os.getenv("FUSION_ALLOW_DEV_SECRETS", "") == "1"


def validate_secrets() -> list[str]:
    """Return a list of secret-configuration problems (empty == fail-open safe).

    With FUSION_ALLOW_DEV_SECRETS=1 the built-in dev defaults are accepted and
    no problem is reported.
    """
    if allow_dev_secrets():
        return []
    problems: list[str] = []
    if not os.getenv("FUSION_GATEWAY_KEY", "").strip():
        problems.append("FUSION_GATEWAY_KEY is missing or empty")
    if not os.getenv("FUSION_VAULT_KEY", "").strip():
        problems.append("FUSION_VAULT_KEY is missing or empty")
    return problems


def require_secret(env_name: str, dev_default: bytes) -> bytes:
    """Return the configured secret, or the dev default when dev mode is on.
    Raises RuntimeError rather than silently using a well-known secret."""
    value = os.getenv(env_name, "").strip()
    if value:
        return value.encode()
    if allow_dev_secrets():
        return dev_default
    raise RuntimeError(
        f"{env_name} is not configured; set it or export FUSION_ALLOW_DEV_SECRETS=1 for local dev"
    )

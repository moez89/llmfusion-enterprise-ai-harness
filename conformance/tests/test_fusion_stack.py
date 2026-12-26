"""A1–A6 config invariants — no Docker required."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STACK = ROOT / "deploy" / "fusion"

FORBIDDEN_CAPS = {
    "execute_code",
    "programmatic_tools",
    "web_search",
    "file_search",
    "subagents",
    "chain",
    "memory",
    "run_in_background",
}
REQUIRED_CAPS = {
    "tools",
    "actions",
    "context",
    "ocr",
    "deferred_tools",
    "artifacts",
    "skills",
    "ask_user_question",
}
REQUIRED_HEADERS = (
    "X-LibreChat-User-Id",
    "X-LibreChat-User-Email",
    "X-LibreChat-User-Role",
    "X-LibreChat-Conversation-Id",
    "X-LibreChat-Message-Id",
)
REQUIRED_MODELS = (
    "direct",
    "council-quick",
    "council-balanced",
    "council-full",
    "fusion-title",
)


def _read(name: str) -> str:
    return (STACK / name).read_text(encoding="utf-8")


def test_mongo_auth_not_noauth():
    compose = _read("docker-compose.yml")
    # Command must enable auth; do not match the comment that mentions upstream --noauth.
    assert 'command: ["mongod", "--auth", "--bind_ip_all"]' in compose
    assert "MONGO_INITDB_ROOT_USERNAME" in compose
    assert "MONGO_INITDB_ROOT_PASSWORD" in compose


def test_compose_wires_gateway_and_librechat():
    compose = _read("docker-compose.yml")
    assert "gateway:" in compose
    assert "8002:8002" in compose
    assert "api:" in compose
    assert "3080:3080" in compose
    assert "librechat.yaml:/app/librechat.yaml" in compose


def test_yaml_lockdown_specs_and_picker():
    y = _read("librechat.yaml")
    assert "enforce: true" in y
    assert "modelSelect: false" in y
    assert "titleModel: \"fusion-title\"" in y
    assert 'name: "LLM Fusion"' in y
    assert "http://gateway:8002/v1" in y
    for h in REQUIRED_HEADERS:
        assert h in y
    for m in REQUIRED_MODELS:
        assert f'"{m}"' in y or f"- {m}" in y or f'model: "{m}"' in y


def test_capability_allowlist_excludes_bypass_flags():
    y = _read("librechat.yaml")
    # capabilities block must list required, must not list forbidden
    cap_start = y.index("capabilities:")
    cap_block = y[cap_start : y.index("modelSpecs:")]
    for cap in REQUIRED_CAPS:
        assert cap in cap_block
    for cap in FORBIDDEN_CAPS:
        assert cap not in cap_block
    assert 'allowedProviders:' in y
    assert '"LLM Fusion"' in y or "- \"LLM Fusion\"" in y or '- "LLM Fusion"' in y


def test_librechat_apikey_is_interpolated_not_hardcoded():
    """F4: a hardcoded placeholder key 401s every LibreChat -> gateway call."""
    y = _read("librechat.yaml")
    assert 'apiKey: "${FUSION_GATEWAY_KEY}"' in y
    assert "FAKESECRET" not in y


def test_compose_gateway_gets_durable_store_env():
    """F6: without these the deployed gateway is memory-only."""
    compose = _read("docker-compose.yml")
    gw_env = compose[compose.index("gateway:"):compose.index("api:")]
    assert "FUSION_DATABASE_URL" in gw_env
    assert "FUSION_VAULT_KEY" in gw_env


def test_env_example_lists_required_keys():
    env = _read(".env.example")
    for key in (
        "FUSION_GATEWAY_KEY",
        "FUSION_VAULT_KEY",
        "FUSION_DATABASE_URL",
        "OPENROUTER_API_KEY",
        "MONGO_USER",
        "MONGO_PASSWORD",
    ):
        assert key in env


def test_dockerfile_exposes_gateway_port():
    df = _read("Dockerfile.gateway")
    assert "8002" in df
    assert "gateway.main:app" in df

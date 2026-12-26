import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("FUSION_GATEWAY_KEY", "test-gateway-key")
# Tests run with the built-in dev secrets; production fails closed instead.
os.environ.setdefault("FUSION_ALLOW_DEV_SECRETS", "1")
# backend.config.load_dotenv() pulls the real key once council_runner is imported.
# Unit tests must never hit OpenRouter unless a test opts in.
os.environ["OPENROUTER_API_KEY"] = ""
# Same for the durable store: tests get in-memory vault/audit unless a test
# sets its own FUSION_DATABASE_URL (test_persist.py does, per-test).
# Set EMPTY rather than popping: load_dotenv() only fills unset keys, so an
# empty value here blocks the real Neon URL from leaking into the suite.
os.environ["FUSION_DATABASE_URL"] = ""
os.environ["DATABASE_URL_FUSION"] = ""
# SECURITY (audit P1-8): NER now defaults to ON and fails closed, so a
# gateway with no reachable sidecar refuses every chat (503). The unit
# suite runs in-process with no sidecar, so declare it OFF here; NER
# behavior itself is covered by test_ner.py with explicit env + mocks.
os.environ.setdefault("FUSION_NER", "0")


@pytest_asyncio.fixture
async def client():
    from gateway.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

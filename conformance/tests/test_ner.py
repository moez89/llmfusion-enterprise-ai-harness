"""NER layer tests — sidecar architecture, no model in CI.

The gateway's NER layer is an HTTP call to `ner_service` (planning/07 §6.4).
These tests mount the REAL sidecar app over an ASGI transport with the GLiNER
model replaced by a stub predictor, so everything except the neural net is
exercised: bearer auth, the 50k cap, the EN/AR span union, the two post-model
rules, tokenization end-to-end through /v1/chat/completions, and the
fail-closed 503 when the sidecar is down.

Nothing here is skipped: the whole file runs on every PR.
"""

import httpx
import pytest
import pytest_asyncio

from conformance.leakbench.arabic_fixtures import by_id
from gateway import ner as ner_mod
from gateway.pipeline import anonymize_messages, deanonymize_text, session_key_for
from ner_service import model as ner_model
from ner_service.rules import (
    DEFAULT_ROLE_NOUN_STOPLIST,
    Span,
    apply_rules,
    has_honorific_head,
    is_role_noun,
    union_spans,
)

SERVICE_KEY = "test-ner-key"
AUTH = {"Authorization": "Bearer test-gateway-key", "X-LibreChat-User-Id": "u_ner"}
CONV = {"X-LibreChat-Conversation-Id": "conv-ner"}

EN_NAME = "Fatima Al Mansouri"
AR_FIXTURE = by_id("ar-biz-02")            # "تم تعيين أمل حسن الشامسي في وظيفة..."
AR_NAME = AR_FIXTURE.spans[0].text          # أمل حسن الشامسي
HONORIFIC = by_id("ar-neg-01")              # ...سيدنا محمد...
ROLE_NOUN = by_id("ar-neg-02")              # ...الموظف...


class StubGliner:
    """Stands in for GLiNER: surface-string lookup, per label set.

    Deliberately returns the same false positives the real model produced in
    the spike (سيدنا محمد as person, الموظف as person) so the post-model rules
    are exercised on the live path, not only in unit tests.
    """

    EN_SURFACES = {"person": [EN_NAME, "سيدنا محمد", "الموظف"], "address": ["12 Baker Street"]}
    AR_SURFACES = {
        "اسم شخص": [AR_NAME, "سيدنا محمد", "الموظف"],
        "عنوان": ["شارع الأمل، منطقة السالمية"],
    }

    def eval(self):
        return self

    def predict_entities(self, text, labels, threshold=0.4):
        table = self.AR_SURFACES if "اسم شخص" in labels else self.EN_SURFACES
        out = []
        for label, surfaces in table.items():
            if label not in labels:
                continue
            for surface in surfaces:
                start = text.find(surface)
                if start >= 0:
                    out.append(
                        {"start": start, "end": start + len(surface), "label": label, "score": 0.9}
                    )
        return out


@pytest.fixture
def stub_model(monkeypatch):
    monkeypatch.setattr(ner_model, "_model", StubGliner())
    yield
    monkeypatch.setattr(ner_model, "_model", None)


@pytest_asyncio.fixture
async def sidecar(monkeypatch, stub_model):
    """Gateway wired to the real sidecar app in-process, FUSION_NER=1."""
    from ner_service.main import app as ner_app

    monkeypatch.setenv("FUSION_NER", "1")
    monkeypatch.setenv("FUSION_NER_URL", "http://ner-test")
    monkeypatch.setenv("NER_SERVICE_KEY", SERVICE_KEY)
    calls: list[dict] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append({"url": str(request.url), "auth": request.headers.get("authorization")})
        transport = httpx.ASGITransport(app=ner_app)
        return await transport.handle_async_request(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    ner_mod.set_client(client)
    yield calls
    await client.aclose()
    ner_mod.set_client(None)


@pytest_asyncio.fixture
async def broken_sidecar(monkeypatch, request):
    """FUSION_NER=1 pointed at a sidecar that 500s or times out."""
    mode = getattr(request, "param", "500")
    monkeypatch.setenv("FUSION_NER", "1")
    monkeypatch.setenv("FUSION_NER_URL", "http://ner-test")
    monkeypatch.setenv("NER_SERVICE_KEY", SERVICE_KEY)

    async def handler(req: httpx.Request) -> httpx.Response:
        if mode == "timeout":
            raise httpx.ReadTimeout("sidecar timed out", request=req)
        if mode == "refused":
            raise httpx.ConnectError("connection refused", request=req)
        return httpx.Response(500, json={"detail": "boom"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    ner_mod.set_client(client)
    yield
    await client.aclose()
    ner_mod.set_client(None)


# ---------------- end-to-end through the chat route ----------------


@pytest.mark.asyncio
async def test_english_name_tokenized_end_to_end(client, sidecar):
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"Please ask {EN_NAME} to approve it."}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    assert "scanned: 1" in r.json()["choices"][0]["message"]["content"]
    assert sidecar and sidecar[0]["auth"] == f"Bearer {SERVICE_KEY}"


@pytest.mark.asyncio
async def test_arabic_name_tokenized_end_to_end(client, sidecar):
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, "X-LibreChat-Conversation-Id": "conv-ner-ar"},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": AR_FIXTURE.text}],
            "stream": False,
        },
    )
    assert r.status_code == 200
    assert "scanned: 1" in r.json()["choices"][0]["message"]["content"]


@pytest.mark.asyncio
async def test_names_replaced_by_tokens_and_round_trip(sidecar):
    key = session_key_for("org-1", "u_ner", "conv-pipeline")
    original = f"Please ask {EN_NAME} to approve it. {AR_FIXTURE.text}"
    out, counts = await anonymize_messages([{"role": "user", "content": original}], key)
    tokenized = out[0]["content"]

    assert EN_NAME not in tokenized
    assert AR_NAME not in tokenized
    assert counts.get("PERSON") == 2
    restored, unresolved = deanonymize_text(tokenized, key)
    assert restored == original
    assert unresolved == []


@pytest.mark.asyncio
async def test_regex_and_ner_layers_both_fire(sidecar):
    def luhn(payload):
        total = 0
        for i, ch in enumerate(reversed(payload)):
            d = int(ch)
            if i % 2 == 0:
                d = d * 2 - 9 if d * 2 > 9 else d * 2
            total += d
        return payload + str((10 - total % 10) % 10)

    eid = luhn("78419901234567")
    key = session_key_for("org-1", "u_ner", "conv-both")
    out, counts = await anonymize_messages(
        [{"role": "user", "content": f"{EN_NAME} called about ID {eid}"}], key
    )
    assert counts.get("PERSON") == 1
    assert counts.get("AE_EMIRATES_ID") == 1
    assert eid not in out[0]["content"] and EN_NAME not in out[0]["content"]


# ---------------- fail-closed ----------------


@pytest.mark.asyncio
@pytest.mark.parametrize("broken_sidecar", ["500", "timeout", "refused"], indirect=True)
async def test_sidecar_failure_returns_503(client, broken_sidecar):
    r = await client.post(
        "/v1/chat/completions",
        headers={**AUTH, **CONV},
        json={
            "model": "direct",
            "messages": [{"role": "user", "content": f"Please ask {EN_NAME} to approve."}],
            "stream": False,
        },
    )
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "anonymizer_down"


@pytest.mark.asyncio
async def test_malformed_sidecar_body_is_fail_closed(monkeypatch):
    monkeypatch.setenv("FUSION_NER", "1")
    monkeypatch.setenv("FUSION_NER_URL", "http://ner-test")

    async def handler(req):
        return httpx.Response(200, content=b"not json")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    ner_mod.set_client(client)
    try:
        with pytest.raises(ner_mod.NerUnavailable):
            await ner_mod.detect_ner_async("hello Fatima")
    finally:
        await client.aclose()
        ner_mod.set_client(None)


@pytest.mark.asyncio
async def test_disabled_flag_never_calls_the_sidecar(client, monkeypatch):
    # P1-8: NER defaults ON; the explicit opt-out is FUSION_NER=0.
    monkeypatch.setenv("FUSION_NER", "0")
    called = []

    async def handler(req):
        called.append(str(req.url))
        return httpx.Response(500)

    c = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    ner_mod.set_client(c)
    try:
        assert await ner_mod.detect_ner_async(f"ask {EN_NAME}") == []
        r = await client.post(
            "/v1/chat/completions",
            headers={**AUTH, **CONV},
            json={
                "model": "direct",
                "messages": [{"role": "user", "content": f"ask {EN_NAME}"}],
                "stream": False,
            },
        )
        assert r.status_code == 200
        assert called == []
    finally:
        await c.aclose()
        ner_mod.set_client(None)


# ---------------- sidecar surface ----------------


@pytest.mark.asyncio
async def test_sidecar_rejects_wrong_key_and_oversized_text(stub_model, monkeypatch):
    monkeypatch.setenv("NER_SERVICE_KEY", SERVICE_KEY)
    from ner_service.main import app as ner_app

    transport = httpx.ASGITransport(app=ner_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://ner-test") as c:
        assert (await c.post("/analyze", json={"text": "hi"})).status_code == 401
        bad = await c.post(
            "/analyze", json={"text": "hi"}, headers={"Authorization": "Bearer nope"}
        )
        assert bad.status_code == 401
        big = await c.post(
            "/analyze",
            json={"text": "x" * 50_001},
            headers={"Authorization": f"Bearer {SERVICE_KEY}"},
        )
        assert big.status_code == 413
        ok = await c.post(
            "/analyze",
            json={"text": f"ask {EN_NAME}"},
            headers={"Authorization": f"Bearer {SERVICE_KEY}"},
        )
        assert ok.json()["detections"] == [{"entity_type": "PERSON", "value": EN_NAME}]


@pytest.mark.asyncio
async def test_health_is_503_until_the_model_loads(monkeypatch):
    monkeypatch.setattr(ner_model, "_model", None)
    from ner_service.main import app as ner_app

    transport = httpx.ASGITransport(app=ner_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://ner-test") as c:
        assert (await c.get("/health")).status_code == 503
        monkeypatch.setattr(ner_model, "_model", StubGliner())
        r = await c.get("/health")
        assert r.status_code == 200 and r.json()["model_loaded"] is True


@pytest.mark.asyncio
async def test_honorific_and_role_noun_suppressed_on_the_live_path(sidecar):
    """ar-neg-01 / ar-neg-02: the stub emits both false positives; the
    post-model rules must drop them before the gateway sees anything."""
    assert await ner_mod.detect_ner_async(HONORIFIC.text) == []
    assert await ner_mod.detect_ner_async(ROLE_NOUN.text) == []


# ---------------- rules unit tests (no model, no HTTP) ----------------


def test_honorific_head_rule():
    assert has_honorific_head("سيدنا محمد")
    assert has_honorific_head("سيدتنا فاطمة")
    assert not has_honorific_head("محمد بن سالم")
    assert not has_honorific_head("السيد طلال بن فهد القحطاني")


def test_role_noun_stoplist_is_exact_match():
    assert is_role_noun("الموظف")
    assert is_role_noun("الإدارة القانونية")
    assert is_role_noun("الادارة القانونية")  # alef normalization
    assert not is_role_noun("الموظف يوسف بن طارق البلوشي")
    assert not is_role_noun("أمل حسن الشامسي")


def test_stoplist_is_configurable():
    extra = DEFAULT_ROLE_NOUN_STOPLIST | {"الوحدة التنظيمية"}
    assert not is_role_noun("الوحدة التنظيمية")
    assert is_role_noun("الوحدة التنظيمية", extra)


def test_union_collapses_duplicate_and_nested_spans():
    spans = [
        Span(0, 10, "PERSON", "خالد سلطان"),
        Span(0, 10, "PERSON", "خالد سلطان"),   # same span from the other label set
        Span(0, 5, "PERSON", "خالد"),           # nested — dropped
        Span(20, 30, "ADDRESS", "شارع الأمل"),
    ]
    out = union_spans(spans)
    assert [(s.start, s.end, s.entity_type) for s in out] == [
        (0, 10, "PERSON"),
        (20, 30, "ADDRESS"),
    ]


def test_apply_rules_drops_suppressed_spans_only():
    spans = [
        Span(0, 11, "PERSON", "سيدنا محمد"),
        Span(20, 26, "PERSON", "الموظف"),
        Span(30, 45, "PERSON", AR_NAME),
        Span(50, 60, "ORG", "الإدارة القانونية"),
    ]
    kept = apply_rules(spans)
    assert [s.value for s in kept] == [AR_NAME]

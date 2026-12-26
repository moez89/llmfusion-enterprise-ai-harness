"""NER layer: HTTP client for the GLiNER sidecar (`ner_service/`).

Opt-in via FUSION_NER=1. The model itself never loads in this process — it is
~1.8 GB resident (planning/07 §6.4), so it runs as its own service and the
gateway calls it over the private network at FUSION_NER_URL.

FAIL-CLOSED: when the layer is enabled and the sidecar is unreachable, slow or
errors, `detect_ner_async` raises `NerUnavailable`. The chat router's existing
anonymizer wrapper turns that into 503 — a request must never reach a provider
with names unscanned while NER is on.

`FUSION_NER_FALLBACK` is reserved for a future in-process degraded mode
(planning/07 §6: CAMeLBERT PERSON-only). It is deliberately NOT implemented
here — the gateway image carries no torch/transformers.
"""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass

import httpx

logger = logging.getLogger("fusion.gateway")

DEFAULT_URL = "http://ner:8003"
DEFAULT_TIMEOUT_S = 10.0

_client: httpx.AsyncClient | None = None


@dataclass(frozen=True)
class Detection:
    entity_type: str
    value: str


class NerUnavailable(RuntimeError):
    """Sidecar unreachable / errored — callers must refuse the request."""


def ner_enabled() -> bool:
    # SECURITY FIX (audit P1-8): default to ON. When unset, NER is active;
    # disable explicitly with FUSION_NER=0 if the sidecar is unavailable
    # (an empty value also disables — docker-compose passes "${FUSION_NER:-}"
    # so stacks stay bootable until the sidecar is healthy). Production must
    # set FUSION_NER=1 (see DEPLOYMENT.md) — fail-closed 503 otherwise.
    return os.getenv("FUSION_NER", "1").strip().lower() in ("1", "true", "yes", "on")


def ner_url() -> str:
    return (os.getenv("FUSION_NER_URL") or DEFAULT_URL).rstrip("/")


def _timeout() -> float:
    try:
        return float(os.getenv("FUSION_NER_TIMEOUT_S", "") or DEFAULT_TIMEOUT_S)
    except ValueError:
        return DEFAULT_TIMEOUT_S


def get_client() -> httpx.AsyncClient:
    """Module-level client — connection reuse across requests."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=_timeout())
    return _client


def set_client(client: httpx.AsyncClient | None) -> None:
    """Test seam: inject a MockTransport-backed client (or None to reset)."""
    global _client
    _client = client


async def aclose() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def detect_ner_async(text: str) -> list[Detection]:
    """PERSON/ADDRESS/ORG/PHONE/EMAIL from the sidecar. [] when disabled."""
    if not ner_enabled() or not text.strip():
        return []
    key = os.getenv("NER_SERVICE_KEY", "")
    try:
        resp = await get_client().post(
            f"{ner_url()}/analyze",
            json={"text": text},
            headers={"Authorization": f"Bearer {key}"},
            timeout=_timeout(),
        )
    except Exception as exc:
        logger.error("NER sidecar call failed: %s: %s", type(exc).__name__, exc)
        raise NerUnavailable("ner sidecar unreachable") from exc
    if resp.status_code != 200:
        logger.error("NER sidecar returned %s", resp.status_code)
        raise NerUnavailable(f"ner sidecar status {resp.status_code}")
    try:
        payload = resp.json()
        return [
            Detection(d["entity_type"], d["value"])
            for d in payload.get("detections", [])
            if d.get("value")
        ]
    except Exception as exc:
        logger.error("NER sidecar returned an unusable body: %s", type(exc).__name__)
        raise NerUnavailable("ner sidecar malformed response") from exc


async def detect_ner_map(texts) -> dict[str, list[Detection]]:
    """Scan distinct texts concurrently -> {text: detections}. {} when disabled."""
    if not ner_enabled():
        return {}
    uniq = [t for t in dict.fromkeys(texts) if t and t.strip()]
    if not uniq:
        return {}
    results = await asyncio.gather(*(detect_ner_async(t) for t in uniq))
    return dict(zip(uniq, results))

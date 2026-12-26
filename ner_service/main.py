"""NER sidecar — GLiNER `urchade/gliner_multi_pii-v1` behind a tiny HTTP API.

Runs as its own service (planning/07 §6.4: ~1.8 GB resident does not belong in
the gateway web process). The gateway calls POST /analyze with FUSION_NER=1 and
fails closed when this service is unreachable.

Request bodies are never logged.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from ner_service import model as ner_model
from ner_service.rules import DEFAULT_ROLE_NOUN_STOPLIST

logging.basicConfig(level=os.getenv("NER_LOG_LEVEL", "INFO"))
logger = logging.getLogger("fusion.ner")

MAX_CHARS = int(os.getenv("NER_MAX_CHARS", "50000"))

_load_error: str | None = None


def _stoplist() -> frozenset[str]:
    extra = os.getenv("NER_ROLE_STOPLIST", "").strip()
    if not extra:
        return DEFAULT_ROLE_NOUN_STOPLIST
    if extra.startswith("!"):  # leading ! replaces the default list entirely
        return frozenset(s.strip() for s in extra[1:].split(",") if s.strip())
    return DEFAULT_ROLE_NOUN_STOPLIST | {s.strip() for s in extra.split(",") if s.strip()}


def _service_key() -> str:
    key = os.getenv("NER_SERVICE_KEY", "")
    if not key:
        raise HTTPException(status_code=500, detail="NER_SERVICE_KEY not configured")
    return key


def _authorize(authorization: Optional[str]) -> None:
    key = _service_key()
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(token.encode(), key.encode()):
        raise HTTPException(status_code=401, detail="Invalid bearer token")


async def _load() -> None:
    global _load_error
    try:
        await asyncio.to_thread(ner_model.load_model)
        logger.info("model ready")
    except Exception as exc:  # startup must not wedge the process silently
        _load_error = f"{type(exc).__name__}: {exc}"
        logger.exception("model load failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_load())
    yield
    task.cancel()


app = FastAPI(title="LLM Fusion NER sidecar", lifespan=lifespan)


class AnalyzeRequest(BaseModel):
    text: str


@app.get("/health")
async def health():
    loaded = ner_model.model_loaded()
    body = {"model_loaded": loaded, "model": ner_model.MODEL_ID}
    if not loaded:
        body["error"] = _load_error
        raise HTTPException(status_code=503, detail=body)
    return body


@app.post("/analyze")
async def analyze(req: AnalyzeRequest, authorization: Optional[str] = Header(default=None)):
    _authorize(authorization)
    if len(req.text) > MAX_CHARS:
        raise HTTPException(status_code=413, detail=f"text exceeds {MAX_CHARS} chars")
    if not ner_model.model_loaded():
        raise HTTPException(status_code=503, detail="model not loaded")
    if not req.text.strip():
        return {"detections": []}
    spans = await asyncio.to_thread(ner_model.predict, req.text, _stoplist())
    return {"detections": [{"entity_type": s.entity_type, "value": s.value} for s in spans]}

"""Consumer-facing Fusion proxy.

Lets the existing llmfusion.app React app use the Fusion gateway (with the
anonymization engine + council specs) through the SAME service and the SAME
auth the consumer already has:

  POST /api/fusion/chat    -> gateway /v1/chat/completions (SSE passthrough)
  GET  /api/fusion/models  -> gateway /v1/models

The gateway bearer key is applied SERVER-SIDE from FUSION_GATEWAY_KEY and
never leaves the process. The user's JWT identity (id, email) is forwarded
as LibreChat identity headers so vault sessions and audit rows are tied to
the real user.
"""

from __future__ import annotations

import os

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..auth import get_current_user
from gateway.main import app as gateway_app

router = APIRouter(prefix="/api/fusion", tags=["fusion"])

_TRANSPORT = httpx.ASGITransport(app=gateway_app)


def _gateway_headers(user) -> dict[str, str]:
    key = os.getenv("FUSION_GATEWAY_KEY", "")
    if not key:
        raise HTTPException(503, "Fusion gateway not configured on this deployment")
    headers = {
        "Authorization": f"Bearer {key}",
        "X-LibreChat-User-Id": str(user.id),
        "X-LibreChat-Org-Id": "default",
    }
    email = getattr(user, "email", None)
    if email:
        headers["X-LibreChat-User-Email"] = email
    return headers


class FusionChatRequest(BaseModel):
    model: str = "direct"
    messages: list[dict] = []
    conversation_id: str | None = None


@router.get("/models")
async def fusion_models(current_user=Depends(get_current_user)):
    async with httpx.AsyncClient(transport=_TRANSPORT, base_url="http://gw") as client:
        r = await client.get("/v1/models", headers=_gateway_headers(current_user))
    if r.status_code != 200:
        raise HTTPException(r.status_code, "gateway error")
    return r.json()


@router.post("/chat")
async def fusion_chat(body: FusionChatRequest, current_user=Depends(get_current_user)):
    headers = _gateway_headers(current_user)
    if body.conversation_id:
        headers["X-LibreChat-Conversation-Id"] = body.conversation_id
    payload = {
        "model": body.model,
        "messages": body.messages,
        "stream": True,
    }
    async with httpx.AsyncClient(transport=_TRANSPORT, base_url="http://gw", timeout=300) as client:
        upstream = await client.send(
            client.build_request("POST", "/v1/chat/completions", headers=headers, json=payload),
            stream=True,
        )
        if upstream.status_code != 200:
            detail = (await upstream.aread()).decode("utf-8", "replace")[:300]
            await upstream.aclose()
            raise HTTPException(upstream.status_code, detail)

        async def passthrough():
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()

        return StreamingResponse(passthrough(), media_type="text/event-stream")

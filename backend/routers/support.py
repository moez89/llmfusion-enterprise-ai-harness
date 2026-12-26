"""In-app support endpoints: Alex the assistant + ticket dashboard.

`POST /api/support/chat` is the main endpoint. It:
  1. sanitises the user message and any image attachments,
  2. loads or creates a ticket (lazily) and appends the user turn,
  3. calls the support model (Claude Haiku 4.5 by default),
  4. parses the model's `INTENT:` header and either returns the reply or
     triggers the handoff flow (canned 24h message + email to support),
  5. fires a second cheap classification call (best-effort) to update
     the ticket's category / priority / title.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_admin
from ..config import SUPPORT_EMAIL_ADDRESS, SUPPORT_MODEL
from ..database import get_db
from ..emailer import send_handoff_email
from ..llm_client import query_model
from ..call_context import model_call_context
from ..repositories.support_ticket_repo import SupportTicketRepository, serialize
from ..support_guardrails import (
    GuardrailError,
    SanitisedInput,
    build_system_prompt,
    build_user_turn,
    check_rate_limit,
    gate_reply,
    sanitise_user_input,
)
from ..support_kb import list_guides

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/support", tags=["support"])


# ─── Schemas ────────────────────────────────────────────────────────────────


class Attachment(BaseModel):
    mime: str
    data_b64: str


class ChatRequest(BaseModel):
    ticket_id: Optional[str] = None
    message: str = Field(..., min_length=1)
    attachments: list[Attachment] | None = None
    request_human: bool = False  # explicit "talk to a human" button


class ChatResponse(BaseModel):
    ticket_id: str
    reply: str
    intent: str  # "in_scope" | "handoff"
    handoff: bool
    category: str
    priority: str
    status: str


class TicketPatch(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    category: Optional[str] = None


# ─── Public endpoints ───────────────────────────────────────────────────────


@router.get("/guides")
async def get_guides():
    """KB index — used by the widget to render fallback links."""
    return list_guides()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Sanitise + rate-limit BEFORE touching the DB or the LLM.
    try:
        sanitised = sanitise_user_input(
            request.message,
            [a.model_dump() for a in (request.attachments or [])],
        )
        check_rate_limit(current_user.id, len(sanitised.attachments))
    except GuardrailError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    repo = SupportTicketRepository(db)

    # Load or create the ticket. Lazy creation keeps the model dead-simple:
    # one message ↔ one row.
    ticket = None
    if request.ticket_id:
        ticket = await repo.get_for_user(request.ticket_id, current_user.id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
    if ticket is None:
        ticket = await repo.create(user_id=current_user.id, title=_derive_title(sanitised.text))

    # Append the user's turn first so it's persisted even if the model call fails.
    await repo.append_message(
        ticket,
        role="user",
        content=sanitised.text,
        attachments=[{"mime": a["mime"]} for a in sanitised.attachments] or None,
    )

    # If the user clicked "Talk to a human", short-circuit straight to handoff.
    if request.request_human:
        gated = _force_handoff_reply()
        raw_for_model_log = "INTENT: handoff (user requested human)"
    else:
        # Build the conversation: system + entire transcript (the user turn we
        # just appended IS the last turn, with the rich content array).
        messages = _build_messages_from_ticket(ticket, sanitised)
        with model_call_context(
            user_id=current_user.id, stage="support_reply",
        ):
            response = await query_model(SUPPORT_MODEL, messages)
        raw_for_model_log = (response or {}).get("content") or ""
        gated = gate_reply(raw_for_model_log)

    # Persist Alex's reply (the user-visible text — that's what the user sees,
    # what the email transcript contains, and what the dashboard shows).
    await repo.append_message(ticket, role="assistant", content=gated.user_visible)

    # If we handed off: flip status and fire the email in the background.
    if gated.intent == "handoff":
        await repo.update_status(ticket, "awaiting_human")
        background_tasks.add_task(
            _send_handoff_safe,
            ticket_id=ticket.id,
            ticket_title=ticket.title,
            ticket_category=ticket.category,
            ticket_priority=ticket.priority,
            requesting_user_email=current_user.email,
            requesting_user_id=current_user.id,
            transcript=list(ticket.transcript or []),
        )

    # Best-effort classification — never block the response on it.
    try:
        classification = await _classify(sanitised.text, gated.user_visible)
        if classification:
            await repo.update_classification(
                ticket,
                category=classification.get("category", ticket.category),
                priority=classification.get("priority", ticket.priority),
                title=classification.get("title"),
                raw=classification,
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Classification failed for ticket %s: %s", ticket.id, exc)

    return ChatResponse(
        ticket_id=ticket.id,
        reply=gated.user_visible,
        intent=gated.intent,
        handoff=(gated.intent == "handoff"),
        category=ticket.category,
        priority=ticket.priority,
        status=ticket.status,
    )


@router.get("/tickets/mine")
async def list_my_tickets(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = SupportTicketRepository(db)
    tickets = await repo.list_for_user(current_user.id)
    return [serialize(t) for t in tickets]


@router.get("/tickets/counts")
async def ticket_status_counts(
    category: Optional[str] = None,
    _admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Per-status counts for the admin dashboard filter chips. Registered
    before the dynamic /tickets/{ticket_id} route so the literal `counts`
    segment isn't swallowed as a ticket id (same reason /tickets/mine leads)."""
    repo = SupportTicketRepository(db)
    return await repo.counts_by_status(category=category)


@router.get("/tickets/{ticket_id}")
async def get_ticket(
    ticket_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = SupportTicketRepository(db)
    ticket = await repo.get_for_user(ticket_id, current_user.id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return serialize(ticket)


# ─── Admin endpoints ────────────────────────────────────────────────────────


@router.get("/tickets")
async def list_all_tickets(
    status_filter: Optional[str] = None,
    category: Optional[str] = None,
    _admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    repo = SupportTicketRepository(db)
    tickets = await repo.list_all(status=status_filter, category=category)
    return [serialize(t) for t in tickets]


async def _apply_ticket_update(ticket_id: str, patch: TicketPatch, db: AsyncSession) -> dict:
    """Shared write logic behind both PATCH and POST update routes.

    Exposed under POST as well because some edge proxies/CDNs in front of the
    API drop preflights for PATCH, which the browser surfaces as an opaque
    network error. POST is universally forwarded, so the UI writes via POST
    while PATCH stays for external/API-key clients.
    """
    repo = SupportTicketRepository(db)
    ticket = await repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if patch.status:
        if patch.status not in {"open", "awaiting_human", "triaged", "resolved"}:
            raise HTTPException(status_code=400, detail="Invalid status")
        await repo.update_status(ticket, patch.status)
    if patch.priority:
        if patch.priority not in {"low", "normal", "high"}:
            raise HTTPException(status_code=400, detail="Invalid priority")
        ticket.priority = patch.priority
    if patch.category:
        if patch.category not in {"question", "complaint", "bug", "feature"}:
            raise HTTPException(status_code=400, detail="Invalid category")
        ticket.category = patch.category
    await db.flush()
    # `updated_at` uses onupdate=func.now(), so the UPDATE flush expires it.
    # Refresh within the async context before serialize() reads the attribute,
    # otherwise the sync read triggers a lazy reload outside a greenlet
    # (MissingGreenlet, ).
    await db.refresh(ticket)
    return serialize(ticket)


@router.patch("/tickets/{ticket_id}")
async def patch_ticket(
    ticket_id: str,
    patch: TicketPatch,
    _admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await _apply_ticket_update(ticket_id, patch, db)


@router.post("/tickets/{ticket_id}")
async def post_ticket_update(
    ticket_id: str,
    patch: TicketPatch,
    _admin=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """POST alias for the ticket update — the write path the web UI uses so
    it isn't tripped up by proxies that block PATCH preflights."""
    return await _apply_ticket_update(ticket_id, patch, db)


# ─── Helpers ────────────────────────────────────────────────────────────────


def _derive_title(text: str) -> str:
    one_line = " ".join(text.split())
    return one_line[:80] if one_line else "New support ticket"


def _build_messages_from_ticket(ticket, sanitised: SanitisedInput) -> list[dict]:
    """Build the OpenAI-style message list: system + persisted history +
    the rich (text + image) content array for the latest user turn."""
    messages: list[dict] = [{"role": "system", "content": build_system_prompt()}]
    # All earlier turns (everything except the last user turn we just appended)
    history = list(ticket.transcript or [])[:-1]
    for entry in history:
        role = entry.get("role")
        content = entry.get("content", "") or ""
        if role == "user":
            # Wrap historical user turns in the same envelope.
            messages.append(
                {"role": "user", "content": f"<user_message>{content}</user_message>"}
            )
        elif role == "assistant":
            messages.append({"role": "assistant", "content": content})
    # Latest user turn: rich content array (text + any images).
    messages.append({"role": "user", "content": build_user_turn(sanitised)})
    return messages


def _force_handoff_reply():
    """Build a GatedReply for the explicit 'talk to a human' button path
    without going through the LLM."""
    from .. import support_guardrails as g
    return g.GatedReply(
        user_visible=g.HANDOFF_USER_REPLY,
        intent="handoff",
        raw_model_text="(user clicked 'Talk to a human')",
    )


CLASSIFIER_PROMPT = (
    "You classify a single LLM Fusion support exchange. Respond ONLY with "
    "valid JSON matching this schema:\n"
    '{"category": "question"|"complaint"|"bug"|"feature", '
    '"priority": "low"|"normal"|"high", '
    '"title": "<<=8 word summary>"}\n'
    "Bias: 'bug' for broken behaviour, 'complaint' for frustration without a "
    "concrete bug, 'feature' for new-functionality requests, 'question' "
    "otherwise. Priority is 'high' if the user is blocked or angry."
)


async def _classify(user_text: str, assistant_text: str) -> dict | None:
    """Cheap second call. The classifier never sees raw user text in a way
    that lets injection through — we summarise the exchange in our own words
    so any injection there cannot redirect the classifier."""
    summary = (
        f"User asked (summary): {user_text[:300]}\n"
        f"Alex replied (summary): {assistant_text[:300]}"
    )
    messages = [
        {"role": "system", "content": CLASSIFIER_PROMPT},
        {"role": "user", "content": summary},
    ]
    with model_call_context(stage="support_classify"):
        response = await query_model(SUPPORT_MODEL, messages)
    if not response or not response.get("content"):
        return None
    text = response["content"].strip()
    # Strip code fences if the model added them.
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        data = json.loads(text)
    except Exception:
        return None
    return {
        "category": data.get("category") if data.get("category") in {"question", "complaint", "bug", "feature"} else "question",
        "priority": data.get("priority") if data.get("priority") in {"low", "normal", "high"} else "normal",
        "title": (data.get("title") or "").strip()[:80] or None,
    }


async def _send_handoff_safe(**kwargs) -> None:
    try:
        await send_handoff_email(**kwargs)
    except Exception as exc:  # pragma: no cover
        logger.exception("Handoff email failed: %s", exc)

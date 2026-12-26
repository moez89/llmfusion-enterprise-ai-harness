"""Conversation endpoints (auth-scoped, DB-backed)."""

import asyncio
import base64
import json
import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any

from types import SimpleNamespace

from ..database import get_db, AsyncSessionLocal
from ..auth import get_current_user
from ..repositories.conversation_repo import ConversationRepository
from ..council import (
    run_full_council, generate_conversation_title, derive_title_from_prompt,
    stage1_collect_responses, stage2_collect_rankings,
    stage3_synthesize_final, calculate_aggregate_rankings, pop_stage_cost,
    chairman_clarify, chairman_followup,
    classify_turn, build_clarification_history, build_chairman_context,
)
from ..call_context import model_call_context
from ..models.attachment import Attachment
from ..models.folder import Folder
from ..storage import r2
from ..usage import authorize_query, record_usage
from .councils import compute_effort_by_model
from ..config import COUNCIL_MODELS, CHAIRMAN_MODEL, CONTEXT_AWARE_COUNCIL_ENABLED
from .. import generation_hub

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

# Strong references to in-flight council background tasks. asyncio only keeps
# weak refs to tasks, so without this a fire-and-forget run could be garbage
# collected mid-execution. Entries are removed on completion.
_background_tasks: set = set()


class SendMessageRequest(BaseModel):
    content: str
    # Base64 `data:` URLs for images attached to this turn. Used by older
    # tier-2 clients that don't have R2 persistence. Empty list = text-only.
    image_data_urls: list[str] = []
    # Persistent attachment ids returned by POST /api/attachments. Resolved
    # server-side: text/PDF extracted_text is appended to `content`; image
    # bytes are fetched from R2, base64-encoded, and added to image_data_urls
    # before fan-out to the council.
    attachment_ids: list[str] = []
    # Effort toggles (composer UI). reasoning_high → extended-thinking-style
    # members run at effort=high; effort_high → OpenAI/Grok-style members run
    # at effort=high. Model-aware: resolved per member by
    # compute_effort_by_model; unaffected members run as-is. Stage 2 always
    # runs at default effort.
    reasoning_high: bool = False
    effort_high: bool = False


async def _resolve_attachments(
    db: AsyncSession,
    user_id: str,
    attachment_ids: List[str],
    content: str,
    image_data_urls: List[str],
) -> tuple[str, List[str], List[Attachment]]:
    """Splice persistent attachments into the prompt/image lists.

    Text/PDF: `extracted_text` is appended under a `--- Attached: <name> ---`
    header, matching the inline tier-1 client behavior. Images: bytes are
    pulled from R2 and base64-encoded into a `data:` URL.

    Returns the (possibly augmented) content + image URLs and the resolved
    Attachment rows so the caller can link them to the persisted user message.
    """
    if not attachment_ids:
        return content, list(image_data_urls), []

    result = await db.execute(
        select(Attachment).where(
            Attachment.id.in_(attachment_ids),
            Attachment.user_id == user_id,
            Attachment.deleted_at.is_(None),
        )
    )
    rows = list(result.scalars().all())

    # Preserve the client-supplied ordering so the prompt reads in the same
    # order the user picked the files.
    by_id = {r.id: r for r in rows}
    ordered = [by_id[i] for i in attachment_ids if i in by_id]

    text_parts: list[str] = []
    extra_image_urls: list[str] = []
    for att in ordered:
        if att.kind == "image":
            try:
                data = await r2.get_object(att.r2_key)
            except Exception:
                # If R2 is unreachable for one image, surface a 502 rather
                # than silently degrading to a council that hasn't seen it.
                raise HTTPException(
                    status_code=502,
                    detail=f"Could not load attachment '{att.filename}' from storage.",
                )
            b64 = base64.b64encode(data).decode("ascii")
            extra_image_urls.append(f"data:{att.mime_type};base64,{b64}")
        else:
            text = att.extracted_text or ""
            note = " (truncated)" if att.text_truncated else ""
            text_parts.append(f"\n\n--- Attached: {att.filename}{note} ---\n{text}")

    new_content = content + "".join(text_parts)
    new_image_urls = list(image_data_urls) + extra_image_urls
    return new_content, new_image_urls, ordered


async def _link_attachments_to_message(
    db: AsyncSession,
    attachments: List[Attachment],
    conversation_id: str,
    message_id: str,
) -> None:
    for att in attachments:
        att.conversation_id = conversation_id
        att.message_id = message_id
    if attachments:
        await db.flush()


def _format_clarifying_questions(questions: list[str]) -> str:
    """Render the chairman's clarifying questions as a user-visible block.

    The structured list also lives in metadata_ for the frontend to render
    nicely; this is the plain-text fallback / message body."""
    if not questions:
        return "Could you share a bit more detail about your question before I take it to the council?"
    lines = ["Before I take this to the council, I'd like to clarify a few things:"]
    for q in questions:
        lines.append(f"- {q}")
    return "\n".join(lines)


def _count_clarification_rounds(messages: list) -> int:
    """How many clarification turns the chairman has already taken in the
    active block (since the last non-clarification assistant message)."""
    count = 0
    for m in reversed(messages):
        role = getattr(m, "role", None)
        if role == "assistant":
            if getattr(m, "turn_type", "council_run") == "clarification":
                count += 1
            else:
                break
    return count


async def _get_council_models(council_id: str | None, db: AsyncSession, user=None) -> tuple[list[str], str]:
    """Returns (member_models, chairman_model) for the given council_id, or the user's
    default council, or the global defaults — in that priority order. Chairman is
    always stripped from member_models defensively."""
    from sqlalchemy import select
    from ..models.council import Council

    council = None
    if council_id:
        result = await db.execute(select(Council).where(Council.id == council_id))
        council = result.scalar_one_or_none()
    if council is None and user is not None and getattr(user, "default_council_id", None):
        result = await db.execute(select(Council).where(Council.id == user.default_council_id))
        council = result.scalar_one_or_none()

    if council:
        members = [m for m in council.member_models if m != council.chairman_model]
        return members, council.chairman_model

    members = [m for m in COUNCIL_MODELS if m != CHAIRMAN_MODEL]
    return members, CHAIRMAN_MODEL


@router.get("")
async def list_conversations(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ConversationRepository(db)
    return await repo.list_for_user(current_user.id)


class CreateConversationRequest(BaseModel):
    council_id: str | None = None


@router.post("")
async def create_conversation(request: CreateConversationRequest = CreateConversationRequest(), current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ConversationRepository(db)
    conv = await repo.create(user_id=current_user.id, council_id=request.council_id)
    return {"id": conv.id, "created_at": conv.created_at.isoformat(), "title": conv.title, "messages": []}


class UpdateConversationRequest(BaseModel):
    title: str | None = None
    # Use sentinel below to distinguish "move to no folder" (null) from "unchanged".
    folder_id: str | None = None
    move_folder: bool = False  # set true when folder_id is being changed (incl. to null)


@router.patch("/{conversation_id}")
async def update_conversation(conversation_id: str, request: UpdateConversationRequest, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Rename a conversation and/or move it into (or out of) a folder."""
    repo = ConversationRepository(db)
    conv = await repo.get_by_id(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if request.title is not None:
        title = request.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="Title cannot be empty")
        conv.title = title[:200]

    if request.move_folder:
        if request.folder_id is not None:
            folder = (await db.execute(
                select(Folder).where(Folder.id == request.folder_id, Folder.user_id == current_user.id)
            )).scalar_one_or_none()
            if folder is None:
                raise HTTPException(status_code=404, detail="Folder not found")
        conv.folder_id = request.folder_id

    await db.flush()
    return {"id": conv.id, "title": conv.title, "folder_id": conv.folder_id}


@router.get("/{conversation_id}")
async def get_conversation(conversation_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ConversationRepository(db)
    conv = await repo.get_full_conversation(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/{conversation_id}/export")
async def export_conversation(conversation_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ConversationRepository(db)
    conv = await repo.get_full_conversation(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    body = render_conversation_markdown(conv)
    filename = conversation_export_filename(conv)
    return Response(
        content=body,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def conversation_export_filename(conv: Dict[str, Any]) -> str:
    """Build ``LLM-Fusion-Chat-{title}-{YYYYMMDD-HHMMSS}.md``.

    Reused by the external (API-key) export endpoint so both surfaces
    produce identically named downloads.
    """
    label = safe_filename(conv.get("title") or "Chat")
    raw_ts = conv.get("created_at")
    ts_dt: datetime | None = None
    if isinstance(raw_ts, str):
        try:
            ts_dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        except ValueError:
            ts_dt = None
    elif isinstance(raw_ts, datetime):
        ts_dt = raw_ts
    if ts_dt is None:
        ts_dt = datetime.now(timezone.utc)
    return f"LLM-Fusion-Chat-{label}-{ts_dt.strftime('%Y%m%d-%H%M%S')}.md"


@router.post("/{conversation_id}/message")
async def send_message(conversation_id: str, request: SendMessageRequest, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ConversationRepository(db)
    conv = await repo.get_by_id(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Enforce plan limits / credit balance before doing any work
    await authorize_query(db, current_user)

    messages = await repo.get_messages(conversation_id)
    is_first_user_message = len(messages) == 0
    # When Option C is gated off, behave exactly as the legacy single-flow
    # council: every turn is treated as a fresh council fan-out and no
    # chairman_clarify / chairman_followup persistence happens (which the
    # current frontend wouldn't render). The classification is still useful
    # for future flips so we compute it either way.
    flow = classify_turn(messages) if CONTEXT_AWARE_COUNCIL_ENABLED else "legacy"

    user_msg = await repo.add_user_message(conversation_id, request.content)
    if is_first_user_message:
        title = await generate_conversation_title(request.content)
        await repo.update_title(conversation_id, title)

    resolved_content, resolved_images, atts = await _resolve_attachments(
        db, current_user.id, request.attachment_ids, request.content, request.image_data_urls,
    )
    await _link_attachments_to_message(db, atts, conversation_id, user_msg.id)

    council_models, chairman_model = await _get_council_models(conv.council_id, db, current_user)
    total_cost_usd = 0.0

    # --- Option C flow: clarifier on turn 1 / mid-clarification ---
    if flow in ("first", "in_clarification"):
        clarification_history = build_clarification_history(messages)
        round_number = _count_clarification_rounds(messages) + 1
        with model_call_context(user_id=current_user.id, conversation_id=conversation_id):
            clarify = await chairman_clarify(
                resolved_content, clarification_history, chairman_model, round_number,
            )
        total_cost_usd += clarify.cost_usd

        if not clarify.ready:
            # Persist the clarification turn and short-circuit. The user replies
            # to it as a normal user message; the next call lands here again.
            content = _format_clarifying_questions(clarify.clarifying_questions)
            meta = {
                "clarifying_questions": clarify.clarifying_questions,
                "chairman_model": chairman_model,
                "round_number": round_number,
            }
            charge_cents = await record_usage(
                db, current_user, total_cost_usd,
                models_used=[chairman_model],
                conversation_id=conversation_id, council_id=conv.council_id, source="web",
            )
            chair_msg = await repo.add_clarification_message(
                conversation_id, content, metadata=meta, cost_cents=charge_cents,
            )
            return {
                "turn_type": "clarification",
                "message_id": chair_msg.id,
                "content": content,
                "clarifying_questions": clarify.clarifying_questions,
                "round_number": round_number,
            }

        # Chairman judged the question ready. Use its clarified phrasing for
        # the council fan-out below.
        resolved_content = clarify.clarified_question or resolved_content

    # --- Option C flow: chairman handles follow-up directly ---
    elif flow == "followup":
        prior_council, chairman_only = build_chairman_context(messages)
        with model_call_context(user_id=current_user.id, conversation_id=conversation_id):
            result = await chairman_followup(
                resolved_content, prior_council, chairman_only, chairman_model,
            )
        total_cost_usd += result.cost_usd
        meta = {
            "chairman_model": chairman_model,
            "rewritten_question": result.rewritten_question,
            "rationale": result.rationale,
        }
        charge_cents = await record_usage(
            db, current_user, total_cost_usd,
            models_used=[chairman_model],
            conversation_id=conversation_id, council_id=conv.council_id, source="web",
        )
        chair_msg = await repo.add_chairman_only_message(
            conversation_id, result.answer,
            metadata=meta, cost_cents=charge_cents,
            escalation_suggested=result.suggests_council_rerun,
        )
        return {
            "turn_type": "chairman_only",
            "message_id": chair_msg.id,
            "answer": result.answer,
            "suggests_council_rerun": result.suggests_council_rerun,
            "rewritten_question": result.rewritten_question,
            "rationale": result.rationale,
        }

    # Council fan-out (turn-1 clarifier said ready, OR no chairman intervention)
    effort_by_model = await compute_effort_by_model(
        council_models + [chairman_model], request.reasoning_high, request.effort_high,
    )
    with model_call_context(user_id=current_user.id, conversation_id=conversation_id):
        stage1, stage2, stage3, metadata = await run_full_council(
            resolved_content, council_models, chairman_model, resolved_images,
            effort_by_model=effort_by_model,
        )

    # Charge the user and log usage
    total_cost_usd += metadata.pop("total_cost_usd", 0.0)
    charge_cents = await record_usage(
        db, current_user, total_cost_usd,
        models_used=council_models + [chairman_model],
        conversation_id=conversation_id, council_id=conv.council_id, source="web",
    )

    await repo.add_assistant_message(
        conversation_id, stage1, stage2, stage3, metadata,
        cost_cents=charge_cents, turn_type="council_run",
    )
    return {"turn_type": "council_run", "stage1": stage1, "stage2": stage2, "stage3": stage3, "metadata": metadata}


def _sse(event: Dict[str, Any]) -> str:
    return f"data: {json.dumps(event)}\n\n"


# SSE headers: no-cache + disable nginx proxy buffering so events flush
# immediately and the long-lived connection isn't held back.
_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


async def _sse_stream_from_hub(message_id: str):
    """Forward a run's hub events to the client as SSE, emitting a heartbeat
    comment every 15s so idle proxies don't close the connection (which would
    blank the page). If the client disconnects, this generator is closed but the
    background run keeps going — the answer is never lost."""
    attached = generation_hub.attach(message_id)
    if attached is None:
        # Run already finished and was evicted — tell the client to reload the
        # conversation from the DB, which now holds the complete answer.
        yield _sse({"type": "reload"})
        return
    replay, q, _done = attached
    try:
        for event in replay:
            yield _sse(event)
        while True:
            try:
                event = await asyncio.wait_for(q.get(), timeout=15.0)
            except asyncio.TimeoutError:
                yield ": ping\n\n"
                continue
            if event is None:  # finish() sentinel
                break
            yield _sse(event)
    finally:
        generation_hub.detach(message_id, q)


@router.post("/{conversation_id}/message/stream")
async def send_message_stream(conversation_id: str, request: SendMessageRequest, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = ConversationRepository(db)
    conv = await repo.get_by_id(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Enforce plan limits / credit balance before any work begins.
    await authorize_query(db, current_user)

    messages = await repo.get_messages(conversation_id)
    is_first = len(messages) == 0
    council_models, chairman_model = await _get_council_models(conv.council_id, db, current_user)

    # Persist the user message + a pending assistant row and resolve attachments,
    # then COMMIT so the background task (its own session) and any reconnecting
    # client can see them.
    user_msg = await repo.add_user_message(conversation_id, request.content)
    # Title the conversation from the prompt IMMEDIATELY so the sidebar stops
    # showing "New Conversation" the instant the first message is sent; the
    # background task upgrades it to a nicer model-generated title when ready.
    if is_first:
        await repo.update_title(conversation_id, derive_title_from_prompt(request.content))
    resolved_content, resolved_images, atts = await _resolve_attachments(
        db, current_user.id, request.attachment_ids, request.content, request.image_data_urls,
    )
    await _link_attachments_to_message(db, atts, conversation_id, user_msg.id)
    assistant_msg = await repo.create_pending_assistant_message(conversation_id)
    await db.commit()
    # Release the request's DB connection back to the pool for the duration of
    # the (long) stream — the response generator below only reads from the hub.
    await db.close()

    message_id = assistant_msg.id

    effort_by_model = await compute_effort_by_model(
        council_models + [chairman_model], request.reasoning_high, request.effort_high,
    )

    # Run the council detached from this request so it survives a tab close.
    generation_hub.start(message_id)
    task = asyncio.create_task(_run_council_task(
        message_id=message_id,
        conversation_id=conversation_id,
        council_id=conv.council_id,
        user_id=current_user.id,
        council_models=council_models,
        chairman_model=chairman_model,
        resolved_content=resolved_content,
        resolved_images=resolved_images,
        is_first=is_first,
        title_source=request.content,
        effort_by_model=effort_by_model,
    ))
    # Hold a strong reference; bare create_task results can be GC'd mid-run.
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    async def gen():
        # First event tells the client which message id to reconnect to.
        yield _sse({"type": "message_id", "message_id": message_id})
        async for chunk in _sse_stream_from_hub(message_id):
            yield chunk

    return StreamingResponse(gen(), media_type="text/event-stream", headers=_SSE_HEADERS)


class CouncilRerunRequest(BaseModel):
    source_message_id: str  # the chairman_only message the user is accepting the rerun on
    rewritten_question: str  # the chairman's self-contained council-ready question
    accepted: bool = True    # set False when the user is explicitly declining
    # When accepting, the rewritten_question is what fires through the council.


@router.post("/{conversation_id}/message/council-rerun")
async def council_rerun(
    conversation_id: str,
    request: CouncilRerunRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """User accepted (or declined) a chairman-suggested council rerun.

    On accept, fires a full council fan-out on the chairman's rewritten
    question and streams progress events just like /message/stream.
    On decline, only marks the source message and returns 204."""
    repo = ConversationRepository(db)
    conv = await repo.get_by_id(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Mark the chairman_only message regardless of accept/decline so the UI
    # can hide the rerun button after the user has answered.
    await repo.mark_escalation_accepted(request.source_message_id, request.accepted)
    await db.commit()

    if not request.accepted:
        return Response(status_code=204)

    # User accepted — enforce credit gate, then fire a council run on the
    # rewritten question. The user message persisted here is the chairman's
    # rewrite (not the user's original follow-up) — that's what reaches the
    # council, and it's what we want to show on the transcript above the
    # council answer.
    await authorize_query(db, current_user)
    council_models, chairman_model = await _get_council_models(conv.council_id, db, current_user)

    user_msg = await repo.add_user_message(conversation_id, request.rewritten_question)
    assistant_msg = await repo.create_pending_assistant_message(conversation_id)
    await db.commit()
    await db.close()

    message_id = assistant_msg.id

    generation_hub.start(message_id)
    task = asyncio.create_task(_run_council_task(
        message_id=message_id,
        conversation_id=conversation_id,
        council_id=conv.council_id,
        user_id=current_user.id,
        council_models=council_models,
        chairman_model=chairman_model,
        resolved_content=request.rewritten_question,
        resolved_images=[],
        is_first=False,
        title_source=request.rewritten_question,
        skip_classification=True,  # user explicitly chose council rerun — no chairman screening
    ))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    async def gen():
        yield _sse({"type": "message_id", "message_id": message_id})
        async for chunk in _sse_stream_from_hub(message_id):
            yield chunk

    return StreamingResponse(gen(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.get("/{conversation_id}/message/{message_id}/stream")
async def reconnect_message_stream(conversation_id: str, message_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Re-attach to an in-flight council run after a tab close / network blip.
    If the run already finished, the hub returns a single 'reload' event so the
    client refreshes the conversation from the DB (which holds the full answer)."""
    repo = ConversationRepository(db)
    conv = await repo.get_by_id(conversation_id, current_user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Verify message belongs to this conversation (P2-16: IDOR guard)
    msg = await repo._get_message(message_id)
    if msg is None or msg.conversation_id != conversation_id:
        raise HTTPException(status_code=404, detail="Message not found")
    
    await db.close()

    async def gen():
        yield _sse({"type": "message_id", "message_id": message_id})
        async for chunk in _sse_stream_from_hub(message_id):
            yield chunk

    return StreamingResponse(gen(), media_type="text/event-stream", headers=_SSE_HEADERS)


async def _run_council_task(
    *,
    message_id: str,
    conversation_id: str,
    council_id: str | None,
    user_id: str,
    council_models: List[str],
    chairman_model: str,
    resolved_content: str,
    resolved_images: List[str],
    is_first: bool,
    title_source: str,
    skip_classification: bool = False,
    effort_by_model: Dict[str, str] | None = None,
) -> None:
    """Background worker: classifies the turn and runs the appropriate flow.

    For 'first' / 'in_clarification': the chairman screens the question. If
    not ready, persists a clarification turn and publishes a single
    clarification event. If ready, falls through to the council fan-out.

    For 'followup': the chairman answers directly. Persists a chairman_only
    turn and publishes a single chairman_only event.

    Otherwise (or when skip_classification=True, used by the council-rerun
    endpoint): runs the full 3-stage council, streaming progress events as
    each stage lands.

    Each DB segment opens its own short-lived AsyncSession so the asyncpg
    connection returns to the pool during the long stage-1/2/3 LLM calls.
    Holding a single session for the whole run let idle connections get
    silently RST by Railway/Cloudflare/Neon (`pool_recycle` only recycles
    pooled connections, not ones already checked out), and the next stage's
    DB write blew up with `asyncpg InterfaceError: connection is closed`.
    """
    pub = generation_hub.publish
    # Telemetry: tag every LLM call this task makes with the request's
    # identity. Set once at the top so every stage/chairman call gets it
    # without each one having to re-declare. The contextvars are scoped to
    # this task, so concurrent council runs don't bleed identity into each
    # other.
    _telemetry_ctx = model_call_context(
        user_id=user_id,
        conversation_id=conversation_id,
        message_id=message_id,
    )
    _telemetry_ctx.__enter__()
    try:
        title_task = None
        if is_first:
            title_task = asyncio.create_task(generate_conversation_title(title_source))

        total_cost_usd = 0.0

        # --- Option C flow classification + chairman branches ---
        # Gated on CONTEXT_AWARE_COUNCIL_ENABLED so production stays on
        # the legacy single-flow council until the frontend can render
        # clarification + chairman_only turns and the rerun button.
        if not skip_classification and CONTEXT_AWARE_COUNCIL_ENABLED:
            async with AsyncSessionLocal() as session:
                repo = ConversationRepository(session)
                history = await repo.get_messages(conversation_id)
            flow = classify_turn(history)

            if flow in ("first", "in_clarification"):
                clarification_history = build_clarification_history(history)
                round_number = _count_clarification_rounds(history) + 1
                pub(message_id, {"type": "clarification_start",
                                 "data": {"round_number": round_number}})
                clarify = await chairman_clarify(
                    resolved_content, clarification_history, chairman_model, round_number,
                )
                total_cost_usd += clarify.cost_usd

                if not clarify.ready:
                    content = _format_clarifying_questions(clarify.clarifying_questions)
                    meta = {
                        "clarifying_questions": clarify.clarifying_questions,
                        "chairman_model": chairman_model,
                        "round_number": round_number,
                    }
                    async with AsyncSessionLocal() as session:
                        repo = ConversationRepository(session)
                        charge_cents = await record_usage(
                            session, SimpleNamespace(id=user_id), total_cost_usd,
                            models_used=[chairman_model],
                            conversation_id=conversation_id, council_id=council_id, source="web",
                        )
                        await repo.finalize_as_clarification(
                            message_id, content, metadata=meta, cost_cents=charge_cents,
                        )
                        await session.commit()
                    pub(message_id, {
                        "type": "clarification_complete",
                        "data": {
                            "content": content,
                            "clarifying_questions": clarify.clarifying_questions,
                            "round_number": round_number,
                        },
                    })
                    pub(message_id, {"type": "complete"})
                    return

                # Chairman ready — use clarified phrasing, fall through to council
                resolved_content = clarify.clarified_question or resolved_content
                pub(message_id, {
                    "type": "clarification_ready",
                    "data": {"clarified_question": resolved_content},
                })

            elif flow == "followup":
                prior_council, chairman_only = build_chairman_context(history)
                pub(message_id, {"type": "chairman_followup_start"})
                result = await chairman_followup(
                    resolved_content, prior_council, chairman_only, chairman_model,
                )
                total_cost_usd += result.cost_usd
                # Chairman produced no usable text (provider failure /
                # empty response). Don't surface a canned apology —
                # fall through to the full council fan-out so the
                # user still gets a real answer. Publish an
                # escalation event so the client can clear the
                # chairman spinner; the stage1/2/3 events that
                # follow drive the rest of the UI.
                if result.failed:
                    pub(message_id, {"type": "chairman_followup_escalated"})
                else:
                    meta = {
                        "chairman_model": chairman_model,
                        "rewritten_question": result.rewritten_question,
                        "rationale": result.rationale,
                    }
                    async with AsyncSessionLocal() as session:
                        repo = ConversationRepository(session)
                        charge_cents = await record_usage(
                            session, SimpleNamespace(id=user_id), total_cost_usd,
                            models_used=[chairman_model],
                            conversation_id=conversation_id, council_id=council_id, source="web",
                        )
                        await repo.finalize_as_chairman_only(
                            message_id, result.answer,
                            metadata=meta, cost_cents=charge_cents,
                            escalation_suggested=result.suggests_council_rerun,
                        )
                        await session.commit()
                    pub(message_id, {
                        "type": "chairman_followup_complete",
                        "data": {
                            "answer": result.answer,
                            "suggests_council_rerun": result.suggests_council_rerun,
                            "rewritten_question": result.rewritten_question,
                            "rationale": result.rationale,
                        },
                    })
                    if title_task:
                        title = await title_task
                        async with AsyncSessionLocal() as session:
                            repo = ConversationRepository(session)
                            await repo.update_title(conversation_id, title)
                            await session.commit()
                        pub(message_id, {"type": "title_complete", "data": {"title": title}})
                    pub(message_id, {"type": "complete"})
                    return

        # --- Council fan-out (existing 3-stage flow) ---

        async def on_stage1(model, payload):
            pub(message_id, {"type": "stage1_model_complete", "data": payload})

        async def on_stage1_delta(model, piece):
            pub(message_id, {"type": "stage1_token", "data": {"model": model, "delta": piece}})

        pub(message_id, {"type": "stage1_start"})
        stage1 = await stage1_collect_responses(
            resolved_content, council_models, resolved_images,
            on_model=on_stage1, on_delta=on_stage1_delta,
            effort_by_model=effort_by_model,
        )
        total_cost_usd += pop_stage_cost(stage1)  # strip internal cost
        async with AsyncSessionLocal() as session:
            repo = ConversationRepository(session)
            await repo.update_message_stage(message_id, "stage1", stage1)
            await session.commit()
        pub(message_id, {"type": "stage1_complete", "data": stage1})

        async def on_stage2(model, payload):
            pub(message_id, {"type": "stage2_model_complete", "data": payload})

        pub(message_id, {"type": "stage2_start"})
        stage2, label_to_model = await stage2_collect_rankings(
            resolved_content, stage1, council_models, on_model=on_stage2,
        )
        total_cost_usd += pop_stage_cost(stage2)
        aggregate = calculate_aggregate_rankings(stage2, label_to_model)
        metadata = {"label_to_model": label_to_model, "aggregate_rankings": aggregate}
        if effort_by_model:
            # Persist which members ran at high effort so exports/replays show
            # the tier used. Stage 2 itself always runs at default effort.
            metadata["reasoning"] = {"high_effort_models": sorted(effort_by_model)}
        async with AsyncSessionLocal() as session:
            repo = ConversationRepository(session)
            await repo.update_message_stage(message_id, "stage2", stage2, metadata=metadata)
            await session.commit()
        pub(message_id, {"type": "stage2_complete", "data": stage2, "metadata": metadata})

        async def on_stage3_delta(piece):
            pub(message_id, {"type": "stage3_token", "data": {"delta": piece}})

        pub(message_id, {"type": "stage3_start"})
        stage3 = await stage3_synthesize_final(
            resolved_content, stage1, stage2, chairman_model, resolved_images,
            on_delta=on_stage3_delta,
            reasoning_effort=(effort_by_model or {}).get(chairman_model),
        )
        total_cost_usd += pop_stage_cost(stage3)
        async with AsyncSessionLocal() as session:
            repo = ConversationRepository(session)
            await repo.update_message_stage(message_id, "stage3", stage3)
            await session.commit()
        pub(message_id, {"type": "stage3_complete", "data": stage3})

        if title_task:
            title = await title_task
            async with AsyncSessionLocal() as session:
                repo = ConversationRepository(session)
                await repo.update_title(conversation_id, title)
                await session.commit()
            pub(message_id, {"type": "title_complete", "data": {"title": title}})

        async with AsyncSessionLocal() as session:
            repo = ConversationRepository(session)
            charge_cents = await record_usage(
                session, SimpleNamespace(id=user_id), total_cost_usd,
                models_used=council_models + [chairman_model],
                conversation_id=conversation_id, council_id=council_id, source="web",
            )
            await repo.complete_message(message_id, cost_cents=charge_cents)
            await session.commit()
        pub(message_id, {"type": "complete"})

    except Exception as e:
        # Report to Sentry — without this, background-task failures are
        # invisible because they never bubble up to FastAPI's request
        # handler (which is where the auto-capture middleware sits).
        # Surfacing them here is how we diagnose stuck-chat reports.
        try:
            import sentry_sdk
            sentry_sdk.capture_exception(e)
        except Exception:
            pass
        # The full exception (str(e)) goes to Sentry/logs only. What we persist
        # and stream to the client must stay user-safe: surface the detail only
        # for an actionable 4xx (e.g. a re-raised validation error); for any
        # internal failure — a DB error, a timeout, or the *provider's* own
        # "insufficient credits" — show a generic message rather than leaking
        # raw internals or confusing it with the user's own credit balance.
        if isinstance(e, HTTPException) and e.status_code < 500:
            user_msg = str(e.detail)
        else:
            user_msg = "The council run hit an unexpected error. Please try again."
        print(f"Council run failed for message {message_id}: {e}")
        try:
            async with AsyncSessionLocal() as session:
                repo = ConversationRepository(session)
                await repo.fail_message(message_id, user_msg)
                await session.commit()
        except Exception:
            pass
        pub(message_id, {"type": "error", "message": user_msg})
    finally:
        generation_hub.finish(message_id)


def safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-._") or "conversation"
    return cleaned[:80]


def render_conversation_markdown(conv: Dict[str, Any]) -> str:
    lines: list[str] = []
    title = conv.get("title") or "Untitled conversation"
    lines.append(f"# {title}")
    lines.append("")

    meta_bits = [f"**Exported from LLM Fusion** · `{conv.get('id', '')}`"]
    if conv.get("created_at"):
        meta_bits.append(f"Created: {conv['created_at']}")
    if conv.get("council_name"):
        members = conv.get("member_count")
        suffix = f" ({members} members)" if members else ""
        meta_bits.append(f"Council: {conv['council_name']}{suffix}")
    lines.append(" · ".join(meta_bits))
    lines.append("")
    lines.append("---")
    lines.append("")

    for idx, msg in enumerate(conv.get("messages") or [], start=1):
        if msg.get("role") == "user":
            lines.append(f"## Q{idx}. You")
            lines.append("")
            lines.append(msg.get("content", "") or "")
            lines.append("")
            atts = msg.get("attachments") or []
            if atts:
                lines.append("**Attachments:**")
                lines.append("")
                for a in atts:
                    size_kb = (a.get("size_bytes") or 0) / 1024
                    lines.append(
                        f"- `{a.get('filename', 'unknown')}` "
                        f"({a.get('kind', 'file')} · {size_kb:.1f} KB · {a.get('mime_type', '')})"
                    )
                lines.append("")
            continue

        lines.append(f"## A{idx}. LLM Fusion")
        lines.append("")

        stage1 = msg.get("stage1") or []
        if stage1:
            lines.append("### Stage 1 — Individual responses")
            lines.append("")
            for item in stage1:
                model = item.get("model", "unknown")
                response = item.get("response", "") or ""
                lines.append(f"#### {model}")
                lines.append("")
                lines.append(response)
                lines.append("")

        metadata = msg.get("metadata") or {}
        aggregate = metadata.get("aggregate_rankings") or []
        if aggregate:
            lines.append("### Stage 2 — Aggregate rankings")
            lines.append("")
            lines.append("| Rank | Model | Avg position | Votes |")
            lines.append("|---|---|---|---|")
            for i, row in enumerate(aggregate, start=1):
                lines.append(
                    f"| {i} | {row.get('model','')} | "
                    f"{row.get('average_rank','')} | {row.get('rankings_count','')} |"
                )
            lines.append("")

        stage2 = msg.get("stage2") or []
        if stage2:
            lines.append("### Stage 2 — Peer evaluations")
            lines.append("")
            for item in stage2:
                model = item.get("model", "unknown")
                lines.append(f"#### {model}")
                lines.append("")
                lines.append(item.get("ranking", "") or "")
                lines.append("")

        stage3 = msg.get("stage3") or {}
        if stage3:
            chair = stage3.get("model", "chairman")
            lines.append(f"### Stage 3 — Final synthesis ({chair})")
            lines.append("")
            lines.append(stage3.get("response", "") or "")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"

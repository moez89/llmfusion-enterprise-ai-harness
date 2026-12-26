"""External REST API for programmatic council access.

POST /api/v1/query — create a conversation and run a full council in one call.
GET/POST/PUT/DELETE /api/v1/councils — council CRUD.
GET /api/v1/models — available model catalogue.
GET /api/v1/conversations — list / get / export conversations.
GET /api/v1/me, /credits, /usage — account info.

Auth: Bearer <lc_...> API key or JWT.
"""

import re
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from ..database import get_db
from ..auth import get_current_user
from ..council import run_full_council, calculate_aggregate_rankings
from ..usage import authorize_query, record_usage
from ..repositories.conversation_repo import ConversationRepository
from ..repositories.billing_repo import BillingRepository
from ..models.council import Council
from ..config import COUNCIL_MODELS, CHAIRMAN_MODEL
from .councils import (
    CouncilCreate, CouncilUpdate, CouncilResponse,
    council_to_response, assert_models_valid, get_models_payload,
    MAX_MEMBER_MODELS, MAX_COUNCILS_PER_USER,
)
from .conversations import render_conversation_markdown, conversation_export_filename

router = APIRouter(prefix="/api/v1", tags=["external-api"])


# ─── Schemas ──────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str
    council_id: str | None = None


# ─── Query ────────────────────────────────────────────────────────────────────

async def _resolve_council(council_id: str | None, user, db: AsyncSession) -> tuple[list[str], str, str | None]:
    """Returns (member_models, chairman_model, council_db_id).
    Resolution order: explicit council_id -> user.default_council_id -> global defaults.
    Chairman is always stripped from member_models defensively."""
    council = None
    if council_id:
        result = await db.execute(
            select(Council).where(
                ((Council.id == council_id) | (Council.template_slug == council_id)),
                (Council.user_id == user.id) | (Council.is_template == True),
            )
        )
        council = result.scalar_one_or_none()
        if not council:
            raise HTTPException(status_code=404, detail="Council not found")
    elif getattr(user, "default_council_id", None):
        result = await db.execute(select(Council).where(Council.id == user.default_council_id))
        council = result.scalar_one_or_none()

    if council:
        members = [m for m in council.member_models if m != council.chairman_model]
        return members, council.chairman_model, council.id

    members = [m for m in COUNCIL_MODELS if m != CHAIRMAN_MODEL]
    return members, CHAIRMAN_MODEL, None


@router.post("/query")
async def external_query(
    request: QueryRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run a question through the LLM Fusion. Returns all 3 stages."""
    if not request.question.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Question cannot be empty")

    await authorize_query(db, current_user)

    member_models, chairman_model, council_db_id = await _resolve_council(
        request.council_id, current_user, db
    )

    conv_repo = ConversationRepository(db)
    conv = await conv_repo.create(user_id=current_user.id, council_id=council_db_id)
    await conv_repo.add_user_message(conv.id, request.question)

    stage1, stage2, stage3, metadata = await run_full_council(
        request.question, member_models, chairman_model
    )

    total_cost_usd = metadata.pop("total_cost_usd", 0.0)

    charge_cents = await record_usage(
        db, current_user, total_cost_usd,
        models_used=member_models + [chairman_model],
        conversation_id=conv.id, council_id=council_db_id, source="api",
    )

    await conv_repo.add_assistant_message(conv.id, stage1, stage2, stage3, metadata, cost_cents=charge_cents)
    await db.commit()

    return {
        "conversation_id": conv.id,
        "question": request.question,
        "stage1": stage1,
        "stage2": stage2,
        "stage3": stage3,
        "metadata": metadata,
    }


# ─── Councils ─────────────────────────────────────────────────────────────────

@router.get("/councils")
async def list_councils(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all councils available to the authenticated user (custom + templates)."""
    result = await db.execute(
        select(Council)
        .where(or_(Council.user_id == current_user.id, Council.is_template == True))
        .order_by(Council.is_template.desc(), Council.name)
    )
    councils = result.scalars().all()
    return [council_to_response(c, current_user.id) for c in councils]


@router.get("/councils/{council_id}")
async def get_council(
    council_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single council by ID."""
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    if not council.is_template and council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    return council_to_response(council, current_user.id)


@router.post("/councils", status_code=status.HTTP_201_CREATED)
async def create_council(
    body: CouncilCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a custom council."""
    count_result = await db.execute(
        select(Council).where(Council.user_id == current_user.id)
    )
    if len(count_result.scalars().all()) >= MAX_COUNCILS_PER_USER:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_COUNCILS_PER_USER} custom councils allowed")

    await assert_models_valid(body.member_models, body.chairman_model)

    council = Council(
        user_id=current_user.id,
        name=body.name,
        description=body.description,
        member_models=body.member_models,
        chairman_model=body.chairman_model,
        is_template=False,
    )
    db.add(council)
    await db.flush()
    await db.refresh(council)
    return council_to_response(council, current_user.id)


@router.put("/councils/{council_id}")
async def update_council(
    council_id: str,
    body: CouncilUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a custom council."""
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    if council.is_template or council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot edit this council")

    if body.name is not None:
        council.name = body.name.strip()
    if body.description is not None:
        council.description = body.description
    if body.member_models is not None:
        if len(body.member_models) > MAX_MEMBER_MODELS:
            raise HTTPException(status_code=400, detail=f"Maximum {MAX_MEMBER_MODELS} members")
        council.member_models = body.member_models
    if body.chairman_model is not None:
        council.chairman_model = body.chairman_model

    if council.chairman_model in council.member_models:
        raise HTTPException(status_code=400, detail="Chairman cannot also be a council member")

    await assert_models_valid(council.member_models, council.chairman_model)
    await db.flush()
    return council_to_response(council, current_user.id)


@router.delete("/councils/{council_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_council(
    council_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a custom council."""
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    if council.is_template or council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot delete this council")

    available = await db.execute(
        select(Council).where(or_(Council.user_id == current_user.id, Council.is_template == True))
    )
    if len(available.scalars().all()) <= 1:
        raise HTTPException(status_code=400, detail="You must keep at least one council")

    if current_user.default_council_id == council.id:
        current_user.default_council_id = None
        db.add(current_user)

    await db.delete(council)


# ─── Models ───────────────────────────────────────────────────────────────────

@router.get("/models")
async def list_models(current_user=Depends(get_current_user)):
    """List all available LLM models from the OpenRouter catalogue."""
    payload = await get_models_payload()
    return {"models": payload["models"]}


# ─── Conversations ────────────────────────────────────────────────────────────

@router.get("/conversations")
async def list_conversations(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all conversations for the authenticated user."""
    repo = ConversationRepository(db)
    return await repo.list_for_user(current_user.id)


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a full conversation with all messages and stages."""
    repo = ConversationRepository(db)
    conv = await repo.get_full_conversation(conversation_id, current_user.id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/conversations/{conversation_id}/export")
async def export_conversation(
    conversation_id: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export a conversation as a Markdown file."""
    repo = ConversationRepository(db)
    conv = await repo.get_full_conversation(conversation_id, current_user.id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    body = render_conversation_markdown(conv)
    filename = conversation_export_filename(conv)
    return Response(
        content=body,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ─── Account & Billing ───────────────────────────────────────────────────────

@router.get("/me")
async def get_me(current_user=Depends(get_current_user)):
    """Get the authenticated user's profile."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "display_name": current_user.display_name,
        "email_verified": current_user.email_verified,
        "default_council_id": current_user.default_council_id,
        "referral_code": current_user.referral_code,
    }


@router.get("/credits")
async def get_credits(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the authenticated user's credit balance.

    1 credit = 1 cent of PAYG-rate usage, so balance_cents IS the credit
    count; balance_credits is an explicit alias.
    """
    repo = BillingRepository(db)
    balance = await repo.get_or_create_balance(current_user.id)
    return {"balance_cents": balance.balance_cents, "balance_credits": balance.balance_cents}


@router.get("/usage")
async def get_usage(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get recent queries and credit transactions."""
    repo = BillingRepository(db)
    logs = await repo.list_query_logs(current_user.id, limit=50)
    txns = await repo.list_transactions(current_user.id, limit=50)

    return {
        "queries": [
            {
                "id": log.id,
                "created_at": log.created_at.isoformat() if log.created_at else None,
                "models_used": log.models_used,
                "total_cost_cents": log.total_cost_cents,
                "source": log.source,
            }
            for log in logs
        ],
        "transactions": [
            {
                "id": txn.id,
                "created_at": txn.created_at.isoformat() if txn.created_at else None,
                "amount_cents": txn.amount_cents,
                "description": txn.description,
            }
            for txn in txns
        ],
    }

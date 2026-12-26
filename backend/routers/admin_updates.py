"""Admin-only product update controls.

Drafts live in Klaviyo's campaign editor; this router lists those drafts for
the team and lets an admin trigger the actual send — recording an audit row
each time. ADMIN_EMAILS in config gates access (no DB column).
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import require_admin
from ..database import get_db
from ..klaviyo import (
    klaviyo_enabled,
    list_draft_campaigns,
    trigger_campaign_send,
)
from ..models.product_update_send import ProductUpdateSend
from ..models.user import User

router = APIRouter(prefix="/api/admin/updates", tags=["admin-updates"])


class DraftCampaign(BaseModel):
    id: str
    name: Optional[str] = None
    created_at: Optional[str] = None
    scheduled_at: Optional[str] = None
    status: Optional[str] = None


class SendRow(BaseModel):
    id: int
    campaign_id: str
    campaign_name: Optional[str] = None
    sent_by_email: Optional[str] = None
    sent_at: datetime


@router.get("/drafts", response_model=list[DraftCampaign])
async def get_drafts(_admin: User = Depends(require_admin)):
    """Klaviyo email campaigns currently in Draft, newest first."""
    if not klaviyo_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Klaviyo is not configured.",
        )
    drafts = await list_draft_campaigns()
    return [DraftCampaign(**d) for d in drafts]


@router.post("/drafts/{campaign_id}/send")
async def send_draft(
    campaign_id: str,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Trigger Klaviyo to actually send the named draft and record an audit row."""
    if not klaviyo_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Klaviyo is not configured.",
        )

    # Snapshot the campaign name before sending so the audit row stays
    # meaningful even if the campaign is renamed/deleted afterwards.
    drafts = await list_draft_campaigns()
    match = next((d for d in drafts if d["id"] == campaign_id), None)
    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found among current drafts.",
        )

    ok, err = await trigger_campaign_send(campaign_id)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Klaviyo rejected the send: {err}",
        )

    row = ProductUpdateSend(
        campaign_id=campaign_id,
        campaign_name=match.get("name"),
        sent_by_user_id=admin.id,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"ok": True, "id": row.id, "sent_at": row.sent_at.isoformat()}


@router.get("/sends", response_model=list[SendRow])
async def get_recent_sends(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    limit: int = 50,
):
    """Last N campaign sends — for the audit log surface on the admin page."""
    stmt = (
        select(ProductUpdateSend, User.email)
        .join(User, User.id == ProductUpdateSend.sent_by_user_id, isouter=True)
        .order_by(ProductUpdateSend.sent_at.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [
        SendRow(
            id=r.id,
            campaign_id=r.campaign_id,
            campaign_name=r.campaign_name,
            sent_by_email=email,
            sent_at=r.sent_at,
        )
        for r, email in rows
    ]

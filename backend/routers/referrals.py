"""Referral endpoints + the signup-time attribution/reward logic."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..auth import get_current_user
from ..models.user import User
from ..repositories.user_repo import UserRepository
from ..repositories.referral_repo import ReferralRepository
from ..repositories.billing_repo import (
    BillingRepository, REFERRAL_REWARD_DESCRIPTION,
)
from ..referrals import (
    REFERRAL_REWARD_CENTS, rewards_earned, referrals_until_next_reward,
    share_messages, MAX_REWARDS,
)
from ..config import FRONTEND_URL, X_HANDLE, INSTAGRAM_HANDLE, LINKEDIN_HANDLE

router = APIRouter(prefix="/api/referrals", tags=["referrals"])


def referral_link(code: str) -> str:
    return f"{FRONTEND_URL.rstrip('/')}/signup?ref={code}"


async def attribute_referral(db: AsyncSession, new_user: User, referral_code: str | None) -> None:
    """Record a referral for a freshly-created user and grant the referrer any
    newly-earned $5 rewards. Safe to call unconditionally; it no-ops when the
    code is missing/invalid, self-referred, or already attributed."""
    if not referral_code:
        return
    code = referral_code.strip().upper()
    if not code:
        return

    user_repo = UserRepository(db)
    referrer = await user_repo.get_by_referral_code(code)
    if referrer is None or referrer.id == new_user.id:
        return

    referral_repo = ReferralRepository(db)
    # Idempotent: a user can only be counted as referred once.
    if await referral_repo.exists_for_referred(new_user.id):
        return

    await user_repo.set_referred_by(new_user, referrer.id)
    await referral_repo.create(referrer.id, new_user.id)

    # Re-evaluate the referrer's reward tier and grant the difference.
    count = await referral_repo.count_for_referrer(referrer.id)
    billing = BillingRepository(db)
    already_granted = await billing.count_referral_rewards(referrer.id)
    earned = rewards_earned(count)
    to_grant = max(0, min(earned, MAX_REWARDS) - already_granted)
    for _ in range(to_grant):
        await billing.add_credits(referrer.id, REFERRAL_REWARD_CENTS, REFERRAL_REWARD_DESCRIPTION)


class ReferralStatus(BaseModel):
    code: str
    link: str
    referred_count: int
    rewards_earned_cents: int
    reward_per_referral_cents: int
    cap_cents: int
    next_milestone_in: int | None
    cap_reached: bool
    x_handle: str
    instagram_handle: str
    linkedin_handle: str
    share_messages: list[str]


@router.get("/me", response_model=ReferralStatus)
async def my_referrals(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_repo = UserRepository(db)
    # Backfill a code for accounts created before the referral program shipped.
    code = current_user.referral_code or await user_repo.assign_referral_code(current_user)

    referral_repo = ReferralRepository(db)
    billing = BillingRepository(db)
    count = await referral_repo.count_for_referrer(current_user.id)
    earned_cents = await billing.referral_rewards_total_cents(current_user.id)
    next_in = referrals_until_next_reward(count)
    link = referral_link(code)

    from ..referrals import REFERRAL_REWARD_CAP_CENTS
    return ReferralStatus(
        code=code,
        link=link,
        referred_count=count,
        rewards_earned_cents=earned_cents,
        reward_per_referral_cents=REFERRAL_REWARD_CENTS,
        cap_cents=REFERRAL_REWARD_CAP_CENTS,
        next_milestone_in=next_in,
        cap_reached=next_in is None,
        x_handle=X_HANDLE,
        instagram_handle=INSTAGRAM_HANDLE,
        linkedin_handle=LINKEDIN_HANDLE,
        share_messages=share_messages(link),
    )


class TrackClickRequest(BaseModel):
    action: str | None = None


@router.post("/track-click")
async def track_click(body: TrackClickRequest, current_user=Depends(get_current_user)):
    # Lightweight analytics hook; not tied to any payout. Intentionally a no-op
    # server-side beyond acknowledging — wire to PostHog/logging later if needed.
    return {"ok": True, "action": body.action}

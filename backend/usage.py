"""Query authorization and usage recording (credit deduction for all plans)."""

import math

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from .repositories.billing_repo import BillingRepository
from .billing import compute_charge_cents, plan_markup


async def authorize_query(db: AsyncSession, user) -> None:
    """Check whether the user is allowed to run another query.

    Pure pay-as-you-go: every user draws from a single prepaid credit
    balance (1 credit = 1 cent; credits never expire). Raises HTTP 402
    (Payment Required) when the balance is depleted.
    """
    repo = BillingRepository(db)
    sub = await repo.get_subscription(user.id)

    if sub is None:
        await repo.provision_new_user(user.id)

    balance = await repo.get_or_create_balance(user.id)
    if balance.balance_cents > 0:
        return

    raise HTTPException(
        status_code=status.HTTP_402_PAYMENT_REQUIRED,
        detail="Insufficient credits. Top up your balance from the Billing page to continue.",
    )


async def record_usage(
    db: AsyncSession,
    user,
    total_cost_usd: float,
    models_used: list,
    conversation_id: str | None = None,
    council_id: str | None = None,
    source: str = "web",
) -> int:
    """Charge the user for a completed query and log it.

    Deducts marked-up credits from the rolling balance for every plan.
    Returns the charge in cents (= credits). The balance may dip slightly
    negative on the final query (authorize requires > 0, deduction has no
    floor) — the next grant or top-up nets it out, same as PAYG always
    behaved.
    """
    repo = BillingRepository(db)
    sub = await repo.get_subscription(user.id)
    plan = await repo.get_plan_by_id(sub.plan_id) if sub else None

    charge_cents = compute_charge_cents(total_cost_usd, plan_markup(plan))
    raw_cost_cents = max(math.ceil(total_cost_usd * 100), 0) if total_cost_usd > 0 else 0

    if charge_cents > 0:
        await repo.deduct_credits(
            user.id, charge_cents,
            description="Council query",
            conversation_id=conversation_id,
        )

    await repo.log_query(
        user_id=user.id,
        models_used=models_used,
        total_cost_cents=charge_cents,
        conversation_id=conversation_id,
        council_id=council_id,
        source=source,
        raw_cost_cents=raw_cost_cents,
    )
    return charge_cents

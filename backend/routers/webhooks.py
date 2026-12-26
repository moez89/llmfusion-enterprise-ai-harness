"""Stripe webhook handler. Idempotent lifecycle event processing.

Pure PAYG: the only purchase flow is a one-time credit top-up via Checkout.
Subscription lifecycle events are no longer handled — the Pro/Scale tiers
were retired (July 2026) with zero subscribers ever, and their Stripe
products/prices are archived. Unknown event types are acknowledged and
ignored, so any stray legacy event is harmless.
"""

from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..billing import construct_webhook_event
from ..repositories.billing_repo import BillingRepository

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


def _field(obj, key, default=None):
    # Stripe typed resources support attribute access but not always .get();
    # plain dicts (tests, older payloads) support .get() but not attribute access.
    if obj is None:
        return default
    value = getattr(obj, key, None)
    if value is None and isinstance(obj, dict):
        value = obj.get(key)
    return default if value is None else value


@router.post("/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    try:
        event = construct_webhook_event(payload, sig)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid webhook signature: {e}")

    repo = BillingRepository(db)
    etype = _field(event, "type")
    obj = _field(_field(event, "data"), "object")

    if etype == "checkout.session.completed":
        await _handle_checkout_completed(repo, obj)
    elif etype == "charge.refunded":
        await _handle_charge_refunded(repo, obj)

    await db.commit()
    return {"received": True}


async def _handle_checkout_completed(repo: BillingRepository, session):
    raw_metadata = _field(session, "metadata") or {}
    if isinstance(raw_metadata, dict):
        metadata = raw_metadata
    elif hasattr(raw_metadata, "to_dict"):
        # Stripe SDK v15 StripeObject: not a dict subclass, no .get; coerce via .to_dict().
        metadata = raw_metadata.to_dict()
    else:
        metadata = {}
    user_id = metadata.get("user_id")
    kind = metadata.get("kind")
    customer_id = _field(session, "customer")

    if not user_id:
        return

    if customer_id:
        await repo.set_stripe_customer(user_id, customer_id)

    if kind == "credits":
        credit_cents = int(metadata.get("credit_cents", "0") or "0")
        if credit_cents > 0:
            await repo.add_credits(
                user_id, credit_cents,
                description="Credit purchase",
                stripe_payment_intent_id=_field(session, "payment_intent"),
            )


def _payment_intent_id(charge) -> str | None:
    """Stripe Charge.payment_intent is a string id, or an expanded object."""
    pi = _field(charge, "payment_intent")
    if pi is None:
        return None
    if isinstance(pi, str):
        return pi or None
    nested = _field(pi, "id")
    return nested if isinstance(nested, str) and nested else None


async def _handle_charge_refunded(repo, charge):
    """Claw back prepaid credits when Stripe reports a (partial) refund.

    `amount_refunded` on the Charge is *cumulative*. We deduct only the
    delta versus refund rows already recorded for that PaymentIntent, so
    Stripe retries and partial→full sequences are idempotent. Unknown
    PaymentIntents (refund of something we never granted) are a 200 no-op.
    """
    pi = _payment_intent_id(charge)
    amount_refunded = int(_field(charge, "amount_refunded") or 0)
    if not pi or amount_refunded <= 0:
        return

    # SECURITY FIX (audit P2-18): atomic read-then-deduct with row-level lock.
    # Prevents concurrent refund webhooks from double-deducting credits.
    purchase = await repo.purchase_by_payment_intent_locked(pi)
    if not purchase:
        return

    already = await repo.refunded_cents_for_payment_intent(pi)
    clawback = min(int(purchase["amount_cents"]), amount_refunded) - already
    if clawback <= 0:
        return

    await repo.deduct_credits(
        purchase["user_id"],
        clawback,
        repo.CREDIT_REFUND_DESCRIPTION,
        stripe_payment_intent_id=pi,
    )

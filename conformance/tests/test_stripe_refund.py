"""charge.refunded claws back prepaid credits (TODO.md Billing Ops Notes).

Goodwill / dashboard refunds currently leave the user's credit balance intact.
The handler must:

- look up the original credit purchase by payment_intent
- claw back only the *newly* refunded amount (partial then full is additive)
- be idempotent on Stripe retries of the same cumulative amount_refunded
- no-op (200) when there is no matching purchase — never 500, never retry-loop
"""

from types import SimpleNamespace

import pytest

from backend.repositories.billing_repo import BillingRepository
from backend.routers.webhooks import _handle_charge_refunded


class FakeRepo:
    CREDIT_REFUND_DESCRIPTION = BillingRepository.CREDIT_REFUND_DESCRIPTION

    def __init__(self, purchases=None, already_refunded=0):
        self.purchases = purchases or {}  # payment_intent -> {user_id, amount_cents}
        self.already_refunded = already_refunded  # cents already clawed for this PI
        self.deductions = []

    async def purchase_by_payment_intent(self, payment_intent_id):
        return self.purchases.get(payment_intent_id)

    async def purchase_by_payment_intent_locked(self, payment_intent_id):
        # P2-18: the locked variant uses SELECT ... FOR UPDATE in production;
        # the fake returns the same data — tests exercise the webhook logic,
        # not the DB lock itself.
        return self.purchases.get(payment_intent_id)

    async def refunded_cents_for_payment_intent(self, payment_intent_id):
        return self.already_refunded

    async def deduct_credits(self, user_id, cents, description, conversation_id=None, stripe_payment_intent_id=None):
        self.deductions.append(
            {
                "user_id": user_id,
                "cents": cents,
                "description": description,
            }
        )
        self.already_refunded += cents


def charge(*, payment_intent="pi_abc", amount_refunded=500, customer="cus_1"):
    return SimpleNamespace(
        payment_intent=payment_intent,
        amount_refunded=amount_refunded,
        customer=customer,
        id="ch_1",
    )


@pytest.mark.asyncio
async def test_full_refund_claws_back_the_purchase():
    repo = FakeRepo(purchases={"pi_abc": {"user_id": "u1", "amount_cents": 500}})
    await _handle_charge_refunded(repo, charge(amount_refunded=500))
    assert repo.deductions == [
        {"user_id": "u1", "cents": 500, "description": "Credit refund"}
    ]


@pytest.mark.asyncio
async def test_partial_then_remainder_is_additive():
    repo = FakeRepo(
        purchases={"pi_abc": {"user_id": "u1", "amount_cents": 2000}},
        already_refunded=500,
    )
    await _handle_charge_refunded(repo, charge(amount_refunded=2000))
    assert repo.deductions[0]["cents"] == 1500


@pytest.mark.asyncio
async def test_retry_of_same_amount_refunded_is_idempotent():
    repo = FakeRepo(
        purchases={"pi_abc": {"user_id": "u1", "amount_cents": 500}},
        already_refunded=500,
    )
    await _handle_charge_refunded(repo, charge(amount_refunded=500))
    assert repo.deductions == []


@pytest.mark.asyncio
async def test_unknown_payment_intent_is_a_noop():
    repo = FakeRepo()
    await _handle_charge_refunded(repo, charge(payment_intent="pi_unknown"))
    assert repo.deductions == []


@pytest.mark.asyncio
async def test_zero_amount_refunded_is_a_noop():
    repo = FakeRepo(purchases={"pi_abc": {"user_id": "u1", "amount_cents": 500}})
    await _handle_charge_refunded(repo, charge(amount_refunded=0))
    assert repo.deductions == []


@pytest.mark.asyncio
async def test_clawback_never_exceeds_original_purchase():
    repo = FakeRepo(purchases={"pi_abc": {"user_id": "u1", "amount_cents": 500}})
    await _handle_charge_refunded(repo, charge(amount_refunded=900))
    assert repo.deductions[0]["cents"] == 500

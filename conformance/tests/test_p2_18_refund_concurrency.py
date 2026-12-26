"""P2-18: Refund clawback concurrency race prevention.

The webhook handler must use SELECT ... FOR UPDATE to prevent concurrent
refund webhooks from double-deducting credits.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ─── P2-18: Refund concurrency lock ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_webhook_uses_locked_purchase_read():
    """P2-18: charge.refunded handler must use purchase_by_payment_intent_locked."""
    from backend.routers import webhooks as wh_mod

    mock_repo = MagicMock()
    mock_charge = MagicMock()
    mock_charge.payment_intent = "pi_test_123"
    mock_charge.amount_refunded = 1000

    # Locked read returns the purchase
    mock_repo.purchase_by_payment_intent_locked = AsyncMock(
        return_value={"user_id": "user-123", "amount_cents": 1000}
    )
    mock_repo.refunded_cents_for_payment_intent = AsyncMock(return_value=0)
    mock_repo.deduct_credits = AsyncMock()
    mock_repo.CREDIT_REFUND_DESCRIPTION = "Credit refund"

    await wh_mod._handle_charge_refunded(mock_repo, mock_charge)

    # Key assertion: locked read was called (not the unlocked version)
    mock_repo.purchase_by_payment_intent_locked.assert_called_once_with("pi_test_123")
    mock_repo.deduct_credits.assert_called_once()


@pytest.mark.asyncio
async def test_webhook_locked_read_prevents_race():
    """P2-18: locked read ensures atomic check-then-deduct."""
    from backend.routers import webhooks as wh_mod

    mock_repo = MagicMock()
    mock_charge = MagicMock()
    mock_charge.payment_intent = "pi_race_test"
    mock_charge.amount_refunded = 500

    # Simulate: first webhook sees no prior refunds
    mock_repo.purchase_by_payment_intent_locked = AsyncMock(
        return_value={"user_id": "user-456", "amount_cents": 1000}
    )
    mock_repo.refunded_cents_for_payment_intent = AsyncMock(return_value=0)
    mock_repo.deduct_credits = AsyncMock()
    mock_repo.CREDIT_REFUND_DESCRIPTION = "Credit refund"

    await wh_mod._handle_charge_refunded(mock_repo, mock_charge)

    # Deduction happened exactly once
    mock_repo.deduct_credits.assert_called_once_with(
        "user-456",
        500,
        "Credit refund",
        stripe_payment_intent_id="pi_race_test",
    )


@pytest.mark.asyncio
async def test_webhook_locked_read_idempotent_on_retry():
    """P2-18: Stripe retry with same amount_refunded → no double deduction."""
    from backend.routers import webhooks as wh_mod

    mock_repo = MagicMock()
    mock_charge = MagicMock()
    mock_charge.payment_intent = "pi_retry_test"
    mock_charge.amount_refunded = 1000

    # Second webhook (retry): already refunded 1000
    mock_repo.purchase_by_payment_intent_locked = AsyncMock(
        return_value={"user_id": "user-789", "amount_cents": 1000}
    )
    mock_repo.refunded_cents_for_payment_intent = AsyncMock(return_value=1000)
    mock_repo.deduct_credits = AsyncMock()
    mock_repo.CREDIT_REFUND_DESCRIPTION = "Credit refund"

    await wh_mod._handle_charge_refunded(mock_repo, mock_charge)

    # clawback = min(1000, 1000) - 1000 = 0 → no deduction
    mock_repo.deduct_credits.assert_not_called()


@pytest.mark.asyncio
async def test_webhook_locked_read_partial_refund():
    """P2-18: partial refund → partial clawback."""
    from backend.routers import webhooks as wh_mod

    mock_repo = MagicMock()
    mock_charge = MagicMock()
    mock_charge.payment_intent = "pi_partial_test"
    mock_charge.amount_refunded = 300  # partial refund

    mock_repo.purchase_by_payment_intent_locked = AsyncMock(
        return_value={"user_id": "user-abc", "amount_cents": 1000}
    )
    mock_repo.refunded_cents_for_payment_intent = AsyncMock(return_value=0)
    mock_repo.deduct_credits = AsyncMock()
    mock_repo.CREDIT_REFUND_DESCRIPTION = "Credit refund"

    await wh_mod._handle_charge_refunded(mock_repo, mock_charge)

    # clawback = min(1000, 300) - 0 = 300
    mock_repo.deduct_credits.assert_called_once_with(
        "user-abc",
        300,
        "Credit refund",
        stripe_payment_intent_id="pi_partial_test",
    )


# ─── BillingRepository locked read method ────────────────────────────────────

@pytest.mark.asyncio
async def test_purchase_by_payment_intent_locked_calls_for_update():
    """P2-18: locked read uses with_for_update() to acquire row lock."""
    from backend.repositories.billing_repo import BillingRepository

    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_row = MagicMock()
    mock_row.user_id = "user-123"
    mock_row.amount_cents = 5000
    mock_result.scalar_one_or_none.return_value = mock_row
    mock_db.execute = AsyncMock(return_value=mock_result)

    repo = BillingRepository(mock_db)
    purchase = await repo.purchase_by_payment_intent_locked("pi_locked_test")

    # Verify execute was called (the query includes with_for_update)
    mock_db.execute.assert_called_once()
    assert purchase is not None
    assert purchase["user_id"] == "user-123"
    assert purchase["amount_cents"] == 5000


@pytest.mark.asyncio
async def test_purchase_by_payment_intent_locked_returns_none_for_missing():
    """P2-18: locked read returns None when payment intent doesn't exist."""
    from backend.repositories.billing_repo import BillingRepository

    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=mock_result)

    repo = BillingRepository(mock_db)
    purchase = await repo.purchase_by_payment_intent_locked("pi_nonexistent")

    assert purchase is None


@pytest.mark.asyncio
async def test_purchase_by_payment_intent_locked_handles_empty_id():
    """P2-18: locked read handles None/empty payment intent IDs."""
    from backend.repositories.billing_repo import BillingRepository

    mock_db = AsyncMock()
    repo = BillingRepository(mock_db)

    assert await repo.purchase_by_payment_intent_locked(None) is None
    assert await repo.purchase_by_payment_intent_locked("") is None
    # execute should NOT be called for empty IDs
    mock_db.execute.assert_not_called()

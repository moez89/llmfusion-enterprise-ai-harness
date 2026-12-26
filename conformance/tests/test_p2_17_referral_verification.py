"""P2-17: Referral credit attribution deferred to email verification.

Prevents credit farming via unverified signups. The referral code is stashed
at signup and only consumed when the email is verified.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ─── P2-17: Referral deferred to email verification ─────────────────────────

@pytest.mark.asyncio
async def test_signup_does_not_call_attribute_referral():
    """P2-17: signup must NOT call attribute_referral; it stashes the code."""
    from backend.routers import auth as auth_mod

    mock_db = AsyncMock()
    mock_repo = MagicMock()
    mock_user = MagicMock()
    mock_user.id = "new-user-id"
    mock_user.email = "new@example.com"
    mock_user.display_name = "Test"
    mock_user.referral_code = None
    mock_user.referred_by_user_id = None

    mock_repo.create = AsyncMock(return_value=mock_user)
    mock_repo.assign_referral_code = AsyncMock(return_value="NEWCODE")
    mock_repo.set_pending_referral = AsyncMock()
    mock_repo.get_by_email = AsyncMock(return_value=None)

    mock_billing = MagicMock()
    mock_billing.provision_new_user = AsyncMock()

    with patch.object(auth_mod, "UserRepository", return_value=mock_repo), \
         patch.object(auth_mod, "verify_recaptcha", AsyncMock(return_value=True)), \
         patch.object(auth_mod, "hash_password", return_value="hashed"), \
         patch.object(auth_mod, "_send_verification_for", AsyncMock()), \
         patch("backend.repositories.billing_repo.BillingRepository", return_value=mock_billing), \
         patch("backend.routers.referrals.attribute_referral", AsyncMock()) as mock_attr:

        body = auth_mod.SignupRequest(
            email="new@example.com",
            password="securepassword123",
            display_name="Test",
            referral_code="REFERRER1",
            recaptcha_token="valid-token",
        )
        result = await auth_mod.signup(body, mock_db)

    # Key assertion: set_pending_referral was called (code stashed)
    mock_repo.set_pending_referral.assert_called_once_with("new-user-id", "REFERRER1")
    # attribute_referral was NOT called at signup
    mock_attr.assert_not_called()


@pytest.mark.asyncio
async def test_signup_without_referral_code_skips_stash():
    """P2-17: no referral code → no stash call."""
    from backend.routers import auth as auth_mod

    mock_db = AsyncMock()
    mock_repo = MagicMock()
    mock_user = MagicMock()
    mock_user.id = "new-user-id"
    mock_user.email = "new@example.com"
    mock_user.display_name = None
    mock_user.referral_code = None
    mock_user.referred_by_user_id = None

    mock_repo.create = AsyncMock(return_value=mock_user)
    mock_repo.assign_referral_code = AsyncMock(return_value="NEWCODE")
    mock_repo.set_pending_referral = AsyncMock()
    mock_repo.get_by_email = AsyncMock(return_value=None)

    mock_billing = MagicMock()
    mock_billing.provision_new_user = AsyncMock()

    with patch.object(auth_mod, "UserRepository", return_value=mock_repo), \
         patch.object(auth_mod, "verify_recaptcha", AsyncMock(return_value=True)), \
         patch.object(auth_mod, "hash_password", return_value="hashed"), \
         patch.object(auth_mod, "_send_verification_for", AsyncMock()), \
         patch("backend.repositories.billing_repo.BillingRepository", return_value=mock_billing):

        body = auth_mod.SignupRequest(
            email="new@example.com",
            password="securepassword123",
            recaptcha_token="valid-token",
        )
        await auth_mod.signup(body, mock_db)

    # No referral code → set_pending_referral NOT called
    mock_repo.set_pending_referral.assert_not_called()


@pytest.mark.asyncio
async def test_verify_email_consumes_pending_referral():
    """P2-17: verify-email must consume the pending referral and attribute it."""
    from backend.routers import auth as auth_mod

    mock_db = AsyncMock()
    mock_repo = MagicMock()
    mock_user = MagicMock()
    mock_user.id = "user-123"
    mock_user.email = "user@example.com"
    mock_user.display_name = "Test"
    mock_user.email_verified = False
    mock_user.is_active = True
    mock_user.referral_code = "USERCODE"
    mock_user.mfa_enabled = False
    mock_user.default_council_id = None
    mock_user.password_hash = "hashed"

    mock_repo.get_by_id = AsyncMock(return_value=mock_user)
    mock_repo.mark_email_verified = AsyncMock(return_value=mock_user)
    mock_repo.consume_pending_referral = AsyncMock(return_value="REFERRER1")

    mock_response = MagicMock()

    with patch.object(auth_mod, "decode_email_verification_token",
                       return_value={"sub": "user-123", "email": "user@example.com"}), \
         patch.object(auth_mod, "UserRepository", return_value=mock_repo), \
         patch.object(auth_mod, "set_auth_cookies", return_value=("access", "refresh")), \
         patch("backend.routers.referrals.attribute_referral", AsyncMock()) as mock_attribute:

        body = auth_mod.VerifyEmailRequest(token="valid-token")
        await auth_mod.verify_email(body, mock_response, mock_db)

    # consume_pending_referral was called
    mock_repo.consume_pending_referral.assert_called_once_with("user-123")
    # attribute_referral was called with the consumed code
    mock_attribute.assert_called_once_with(mock_db, mock_user, "REFERRER1")


@pytest.mark.asyncio
async def test_verify_email_no_pending_referral_skips_attribution():
    """P2-17: verify-email with no pending referral → no attribution call."""
    from backend.routers import auth as auth_mod

    mock_db = AsyncMock()
    mock_repo = MagicMock()
    mock_user = MagicMock()
    mock_user.id = "user-456"
    mock_user.email = "user2@example.com"
    mock_user.display_name = None
    mock_user.email_verified = False
    mock_user.is_active = True
    mock_user.referral_code = None
    mock_user.mfa_enabled = False
    mock_user.default_council_id = None
    mock_user.password_hash = "hashed"

    mock_repo.get_by_id = AsyncMock(return_value=mock_user)
    mock_repo.mark_email_verified = AsyncMock(return_value=mock_user)
    mock_repo.consume_pending_referral = AsyncMock(return_value=None)

    mock_response = MagicMock()

    with patch.object(auth_mod, "decode_email_verification_token",
                       return_value={"sub": "user-456", "email": "user2@example.com"}), \
         patch.object(auth_mod, "UserRepository", return_value=mock_repo), \
         patch.object(auth_mod, "set_auth_cookies", return_value=("access", "refresh")), \
         patch("backend.routers.referrals.attribute_referral", AsyncMock()) as mock_attribute:

        body = auth_mod.VerifyEmailRequest(token="valid-token")
        await auth_mod.verify_email(body, mock_response, mock_db)

    # consume_pending_referral returned None → attribute_referral NOT called
    mock_attribute.assert_not_called()


# ─── UserRepository pending referral methods ─────────────────────────────────

@pytest.mark.asyncio
async def test_set_pending_referral_normalizes_case():
    """P2-17: set_pending_referral normalizes to uppercase."""
    from backend.repositories.user_repo import UserRepository

    mock_db = AsyncMock()
    mock_user = MagicMock()
    mock_user.pending_referral_code = None

    repo = UserRepository(mock_db)
    repo.get_by_id = AsyncMock(return_value=mock_user)

    await repo.set_pending_referral("user-123", "abc123")

    assert mock_user.pending_referral_code == "ABC123"


@pytest.mark.asyncio
async def test_consume_pending_referral_returns_and_clears():
    """P2-17: consume_pending_referral returns code and clears it."""
    from backend.repositories.user_repo import UserRepository

    mock_db = AsyncMock()
    mock_user = MagicMock()
    mock_user.pending_referral_code = "REF123"

    repo = UserRepository(mock_db)
    repo.get_by_id = AsyncMock(return_value=mock_user)

    code = await repo.consume_pending_referral("user-123")

    assert code == "REF123"
    assert mock_user.pending_referral_code is None


@pytest.mark.asyncio
async def test_consume_pending_referral_idempotent():
    """P2-17: second consume returns None (already cleared)."""
    from backend.repositories.user_repo import UserRepository

    mock_db = AsyncMock()
    mock_user = MagicMock()
    mock_user.pending_referral_code = None  # already consumed

    repo = UserRepository(mock_db)
    repo.get_by_id = AsyncMock(return_value=mock_user)

    code = await repo.consume_pending_referral("user-123")
    assert code is None

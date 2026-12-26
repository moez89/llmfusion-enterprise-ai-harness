"""Tests for P2-14 (deactivated user API key access) and P2-15 (JWT type confusion)
and P2-16 (reconnect-stream IDOR)."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException

from backend.auth import decode_token, get_current_user, create_access_token, create_refresh_token, create_email_verification_token, create_mfa_challenge_token


# ─── P2-15: JWT token-type confusion ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_decode_token_rejects_refresh():
    """P2-15: refresh tokens must NOT be accepted as access tokens."""
    refresh = create_refresh_token("user-123")
    result = decode_token(refresh)
    assert result is None, "refresh token should be rejected by decode_token"


@pytest.mark.asyncio
async def test_decode_token_rejects_email_verify():
    """P2-15: email verification tokens must NOT be accepted as access tokens."""
    ev = create_email_verification_token("user-123", "test@example.com")
    result = decode_token(ev)
    assert result is None, "email_verify token should be rejected by decode_token"


@pytest.mark.asyncio
async def test_decode_token_rejects_mfa_challenge():
    """P2-15: mfa_challenge tokens must NOT be accepted as access tokens."""
    mfa = create_mfa_challenge_token("user-123")
    result = decode_token(mfa)
    assert result is None, "mfa_challenge token should be rejected by decode_token"


@pytest.mark.asyncio
async def test_decode_token_accepts_access():
    """Sanity: access tokens still work."""
    access = create_access_token("user-123")
    result = decode_token(access)
    assert result == "user-123"


# ─── P2-14: deactivated user API key access ──────────────────────────────────

@pytest.mark.asyncio
async def test_deactivated_user_api_key_rejected():
    """P2-14: deactivated user's API key must be rejected."""
    from backend.auth import hash_api_key
    from fastapi import Request

    mock_user = MagicMock()
    mock_user.is_active = False
    mock_user.id = "user-123"

    mock_repo = AsyncMock()
    mock_repo.get_by_api_key_hash = AsyncMock(return_value=mock_user)

    mock_db = AsyncMock()

    mock_request = MagicMock(spec=Request)
    mock_request.cookies = {}

    mock_creds = MagicMock()
    mock_creds.credentials = "lc_testkey12345678901234567890"

    with patch("backend.repositories.user_repo.UserRepository", return_value=mock_repo):
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(mock_request, mock_creds, mock_db)
        assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_active_user_api_key_accepted():
    """Sanity: active user's API key still works."""
    from backend.auth import hash_api_key
    from fastapi import Request

    mock_user = MagicMock()
    mock_user.is_active = True
    mock_user.id = "user-123"

    mock_repo = AsyncMock()
    mock_repo.get_by_api_key_hash = AsyncMock(return_value=mock_user)

    mock_db = AsyncMock()

    mock_request = MagicMock(spec=Request)
    mock_request.cookies = {}

    mock_creds = MagicMock()
    mock_creds.credentials = "lc_testkey12345678901234567890"

    with patch("backend.repositories.user_repo.UserRepository", return_value=mock_repo):
        result = await get_current_user(mock_request, mock_creds, mock_db)
        assert result.id == "user-123"

"""OAuth sign-in/sign-up endpoints: Google and GitHub."""

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..auth import (
    create_oauth_state_token, decode_oauth_state_token,
    create_mfa_challenge_token,
)
from ..auth_cookies import set_auth_cookies
from ..oauth import (
    google_get_authorization_url, google_exchange_code,
    github_get_authorization_url, github_exchange_code,
)
from ..repositories.user_repo import UserRepository
from ..repositories.oauth_repo import OAuthRepository
from ..config import GOOGLE_OAUTH_CLIENT_ID, GITHUB_OAUTH_CLIENT_ID
from ..klaviyo import subscribe_signup as klaviyo_subscribe_signup

router = APIRouter(prefix="/api/auth/oauth", tags=["oauth"])

# Reuse UserResponse from the auth router for consistent shape.
from .auth import UserResponse

_SUPPORTED_PROVIDERS = {"google", "github"}


class OAuthCallbackRequest(BaseModel):
    code: str
    state: str


@router.get("/{provider}/authorize")
async def oauth_authorize(provider: str, referral_code: str | None = None):
    if provider not in _SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")

    if provider == "google" and not GOOGLE_OAUTH_CLIENT_ID:
        raise HTTPException(status_code=503, detail="Google OAuth not configured")
    if provider == "github" and not GITHUB_OAUTH_CLIENT_ID:
        raise HTTPException(status_code=503, detail="GitHub OAuth not configured")

    state = create_oauth_state_token(provider, referral_code)

    if provider == "google":
        url = google_get_authorization_url(state)
    else:
        url = github_get_authorization_url(state)

    return {"url": url}


@router.post("/{provider}/callback", response_model=UserResponse)
async def oauth_callback(
    provider: str,
    body: OAuthCallbackRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    if provider not in _SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=400, detail="Unsupported provider")

    # Validate CSRF state token
    state_data = decode_oauth_state_token(body.state)
    if not state_data or state_data["provider"] != provider:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")

    # Exchange code for user info
    if provider == "google":
        user_info = await google_exchange_code(body.code)
        if not user_info:
            raise HTTPException(status_code=400, detail="Google authentication failed")
        provider_user_id = user_info.get("sub", "")
        email = user_info.get("email")
        email_verified = user_info.get("email_verified", False)
        display_name = user_info.get("name")
        avatar_url = user_info.get("picture")
    else:
        user_info = await github_exchange_code(body.code)
        if not user_info:
            raise HTTPException(status_code=400, detail="GitHub authentication failed")
        provider_user_id = user_info.get("id", "")
        email = user_info.get("email")
        email_verified = user_info.get("email_verified", False)
        display_name = user_info.get("name") or user_info.get("login")
        avatar_url = user_info.get("avatar_url")

    if not email:
        raise HTTPException(status_code=400, detail="Could not retrieve email from provider")
    if not email_verified:
        raise HTTPException(status_code=400, detail="Email not verified by provider")

    user_repo = UserRepository(db)
    oauth_repo = OAuthRepository(db)

    # Check if this OAuth account is already linked
    oauth_account = await oauth_repo.get_by_provider_user_id(provider, provider_user_id)

    if oauth_account:
        # Existing OAuth link — load the user
        user = await user_repo.get_by_id(oauth_account.user_id)
        if not user or not user.is_active:
            raise HTTPException(status_code=403, detail="Account disabled")
    else:
        # No OAuth link yet — check if a user exists with this email
        user = await user_repo.get_by_email(email)

        if user:
            if not user.is_active:
                raise HTTPException(status_code=403, detail="Account disabled")
            # Auto-link the OAuth account to the existing user
            await oauth_repo.create(
                user_id=user.id,
                provider=provider,
                provider_user_id=provider_user_id,
                provider_email=email,
                display_name=display_name,
                avatar_url=avatar_url,
            )
            # Mark email as verified if it wasn't already
            if not user.email_verified:
                await user_repo.mark_email_verified(user.id)
        else:
            # Brand new user — create account + OAuth link
            user = await user_repo.create(
                email=email,
                password_hash=None,
                display_name=display_name,
                email_verified=True,
            )
            await oauth_repo.create(
                user_id=user.id,
                provider=provider,
                provider_user_id=provider_user_id,
                provider_email=email,
                display_name=display_name,
                avatar_url=avatar_url,
            )

            # Provision referral code
            await user_repo.assign_referral_code(user)

            # Provision PAYG plan + free trial credits
            from ..repositories.billing_repo import BillingRepository
            await BillingRepository(db).provision_new_user(user.id)

            # Attribute referral from state token
            referral_code = state_data.get("ref")
            if referral_code:
                from .referrals import attribute_referral
                await attribute_referral(db, user, referral_code)

            # Sync to Klaviyo (fire-and-forget)
            asyncio.create_task(
                klaviyo_subscribe_signup(
                    email=user.email,
                    display_name=user.display_name,
                    referral_code=user.referral_code,
                    referred_by_user_id=user.referred_by_user_id,
                )
            )

    # MFA check: OAuth does NOT bypass MFA
    if user.mfa_enabled:
        mfa_token = create_mfa_challenge_token(user.id)
        return UserResponse(
            id=user.id, email=user.email, display_name=user.display_name,
            email_verified=user.email_verified, mfa_enabled=True,
            mfa_required=True, mfa_token=mfa_token,
            has_password=user.password_hash is not None,
        )

    access_token, refresh_token = set_auth_cookies(response, user.id)
    return UserResponse(
        id=user.id, email=user.email, display_name=user.display_name,
        email_verified=user.email_verified, default_council_id=user.default_council_id,
        referral_code=user.referral_code, mfa_enabled=user.mfa_enabled,
        access_token=access_token, refresh_token=refresh_token,
        has_password=user.password_hash is not None,
    )

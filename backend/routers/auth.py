"""Authentication endpoints: signup, login, logout, refresh, me."""

import time
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, Request, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..auth import (
    hash_password, verify_password,
    decode_token,
    create_mfa_challenge_token,
    create_email_verification_token, decode_email_verification_token,
    get_current_user,
)
from ..auth_cookies import set_auth_cookies, cookie_kwargs
from ..repositories.user_repo import UserRepository
from ..config import (
    COOKIE_DOMAIN,
    FRONTEND_URL,
)
from ..recaptcha import verify_recaptcha
from ..klaviyo import subscribe_signup as klaviyo_subscribe_signup
from ..emailer import send_verification_email

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Per-email cooldown for the resend endpoint, in seconds. In-memory only — fine
# for a single-worker dev/prod node; if we ever shard the API, move this to
# Redis. Keyed on lowercased email; the cooldown protects both the inbox and
# Resend quota from a refresh-spamming user.
_RESEND_COOLDOWN_SECONDS = 60
_resend_last_sent: dict[str, float] = {}



class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    display_name: str | None = None
    recaptcha_token: str | None = None
    referral_code: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str | None
    email_verified: bool
    default_council_id: str | None = None
    referral_code: str | None = None
    mfa_enabled: bool = False
    # Bearer tokens — populated on signup/login/refresh so the SPA can keep them
    # in localStorage (fallback for browsers that block our auth cookies). On
    # /me they are omitted.
    access_token: str | None = None
    refresh_token: str | None = None
    has_password: bool = True
    # MFA challenge: set only when login requires a second factor.
    mfa_required: bool = False
    mfa_token: str | None = None


class SignupResponse(BaseModel):
    """Signup no longer auto-logs the user in — the inbox is the next step.

    The frontend keys off `verification_pending` to route to the
    "check your email" page instead of /app/chat.
    """
    verification_pending: bool = True
    email: str


class VerifyEmailRequest(BaseModel):
    token: str


class ResendVerificationRequest(BaseModel):
    email: EmailStr


async def _send_verification_for(user) -> None:
    """Issue a fresh verification token and email it. Best-effort; never raises.

    Centralized so signup and the resend endpoint emit identical links.
    """
    token = create_email_verification_token(user.id, user.email)
    verify_url = f"{FRONTEND_URL.rstrip('/')}/verify-email?token={quote(token)}"
    await send_verification_email(
        to_email=user.email,
        verify_url=verify_url,
        display_name=user.display_name,
    )




@router.post("/signup", response_model=SignupResponse)
async def signup(body: SignupRequest, db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    if await repo.get_by_email(body.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    if len(body.password) < 8:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Password must be at least 8 characters")

    if not await verify_recaptcha(body.recaptcha_token):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="reCAPTCHA verification failed. Please try again.")

    user = await repo.create(
        email=body.email,
        password_hash=hash_password(body.password),
        display_name=body.display_name,
    )

    # Give the new account its own shareable referral code.
    await repo.assign_referral_code(user)

    # Provision PAYG plan + free trial credits for the new account
    from ..repositories.billing_repo import BillingRepository
    await BillingRepository(db).provision_new_user(user.id)

    # SECURITY FIX (audit P2-17): referral attribution deferred to email
    # verification. Prevents unverified signups from farming referral credits.
    # The referral_code is stored on the user record and consumed in /verify-email.
    if body.referral_code:
        await repo.set_pending_referral(user.id, body.referral_code)

    # Sync to Klaviyo so this signup lands in the product-updates audience.
    # Fire-and-forget: we never want an ESP outage to affect signup latency
    # or success — the function itself swallows and logs all errors.
    import asyncio
    asyncio.create_task(
        klaviyo_subscribe_signup(
            email=user.email,
            display_name=user.display_name,
            referral_code=user.referral_code,
            referred_by_user_id=user.referred_by_user_id,
        )
    )

    # Send the verification email. No auth cookies are set — the user must
    # click the link before they can log in (see /verify-email and /login).
    await _send_verification_for(user)
    _resend_last_sent[user.email.lower()] = time.monotonic()
    return SignupResponse(verification_pending=True, email=user.email)


@router.post("/login", response_model=UserResponse)
async def login(body: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    user = await repo.get_by_email(body.email)
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    # Block login until the email is confirmed. Structured detail lets the
    # frontend branch on `code` rather than parsing the message string and
    # surface a "resend verification email" affordance with the address
    # already populated.
    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "email_not_verified", "email": user.email},
        )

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


@router.post("/verify-email", response_model=UserResponse)
async def verify_email(body: VerifyEmailRequest, response: Response, db: AsyncSession = Depends(get_db)):
    """Consume an email-verification link. On success, also logs the user in
    by setting auth cookies — saves them an extra password entry right after
    proving they own the address."""
    claim = decode_email_verification_token(body.token)
    if not claim:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_or_expired_token"},
        )
    repo = UserRepository(db)
    user = await repo.get_by_id(claim["sub"])
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_or_expired_token"},
        )
    # Reject tokens minted for a stale email — if the user changed their
    # address after the link was issued, the old link should no longer work.
    if user.email != claim["email"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_or_expired_token"},
        )

    # Idempotent: a second click still issues fresh cookies so the user lands
    # in the app instead of seeing an error.
    first_verification = not user.email_verified
    if first_verification:
        await repo.mark_email_verified(user.id)

        # P2-17: now that the email is proven, attribute the stashed referral
        # and reward the referrer. Doing this here (not at signup) stops
        # credit farming via throwaway unverified accounts.
        pending_code = await repo.consume_pending_referral(user.id)
        if pending_code:
            from .referrals import attribute_referral
            await attribute_referral(db, user, pending_code)

        # Fire a Klaviyo event so the "Welcome" Flow (configured in the
        # Klaviyo dashboard) triggers exactly once, only after the address
        # is proven deliverable. Fire-and-forget — Klaviyo outages can never
        # block a verification click.
        import asyncio
        from datetime import datetime, timezone
        from ..klaviyo import track_event as klaviyo_track_event
        asyncio.create_task(
            klaviyo_track_event(
                email=user.email,
                metric_name="Verified Email",
                properties={
                    "user_id": user.id,
                    "display_name": user.display_name,
                    "referral_code": user.referral_code,
                },
                # Stamp the profile itself so dashboard-side segments can
                # filter signups by verification status without re-querying
                # the metric stream. `Verified` lights up the segment filter
                # the user asked for; `Verified At` is the timestamp for any
                # cohort / windowed analysis later.
                profile_properties={
                    "Verified": True,
                    "Verified At": datetime.now(timezone.utc).isoformat(),
                },
            )
        )

    access_token, refresh_token = set_auth_cookies(response, user.id)
    return UserResponse(
        id=user.id, email=user.email, display_name=user.display_name,
        email_verified=True, default_council_id=user.default_council_id,
        referral_code=user.referral_code, mfa_enabled=user.mfa_enabled,
        access_token=access_token, refresh_token=refresh_token,
        has_password=user.password_hash is not None,
    )


@router.post("/resend-verification-email")
async def resend_verification_email(body: ResendVerificationRequest, db: AsyncSession = Depends(get_db)):
    """Re-send the verification email. Always returns a generic 200 to avoid
    leaking which emails exist in the database."""
    generic_ok = {"ok": True, "message": "If an account with that email exists, a verification link has been sent."}

    key = body.email.lower()
    now = time.monotonic()
    last = _resend_last_sent.get(key, 0.0)
    if now - last < _RESEND_COOLDOWN_SECONDS:
        # Silently no-op inside the cooldown — same generic response so a
        # caller can't infer existence by timing or status code.
        return generic_ok

    repo = UserRepository(db)
    user = await repo.get_by_email(body.email)
    if user is None or not user.is_active or user.email_verified:
        return generic_ok

    _resend_last_sent[key] = now
    await _send_verification_for(user)
    return generic_ok


@router.post("/logout")
async def logout(response: Response):
    domain_kw = {"domain": COOKIE_DOMAIN} if COOKIE_DOMAIN else {}
    response.delete_cookie("access_token", **domain_kw)
    response.delete_cookie("refresh_token", **domain_kw)
    return {"ok": True}


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


@router.post("/refresh")
async def refresh(
    request: Request, response: Response,
    body: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    # Accept the refresh token from (in order): cookie, JSON body, or
    # Authorization: Bearer header — so it works even when cookies are blocked.
    token = request.cookies.get("refresh_token")
    if not token and body is not None:
        token = body.refresh_token
    if not token:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No refresh token")

    user_id = decode_token(token)
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    # Rotate: issue a fresh refresh token each time so active sessions never expire.
    access_token, refresh_token = set_auth_cookies(response, user.id)
    return {"access_token": access_token, "refresh_token": refresh_token}


@router.get("/me", response_model=UserResponse)
async def me(current_user=Depends(get_current_user)):
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        display_name=current_user.display_name,
        email_verified=current_user.email_verified,
        default_council_id=current_user.default_council_id,
        referral_code=current_user.referral_code,
        mfa_enabled=current_user.mfa_enabled,
        has_password=current_user.password_hash is not None,
    )


class UpdateProfileRequest(BaseModel):
    display_name: str | None = None
    default_council_id: str | None = None


@router.put("/me", response_model=UserResponse)
async def update_me(body: UpdateProfileRequest, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = UserRepository(db)
    user = current_user
    if body.display_name is not None:
        user = await repo.update_display_name(current_user.id, body.display_name)
    if body.default_council_id is not None:
        from sqlalchemy import select
        from ..models.council import Council
        result = await db.execute(select(Council).where(Council.id == body.default_council_id))
        council = result.scalar_one_or_none()
        if council is None:
            raise HTTPException(status_code=404, detail="Council not found")
        if not council.is_template and council.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Cannot use a council you don't own")
        user = await repo.set_default_council(current_user.id, body.default_council_id)
    return UserResponse(
        id=user.id, email=user.email, display_name=user.display_name,
        email_verified=user.email_verified, default_council_id=user.default_council_id,
        referral_code=user.referral_code, mfa_enabled=user.mfa_enabled,
        has_password=user.password_hash is not None,
    )


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


@router.put("/password", response_model=UserResponse)
async def change_password(
    body: ChangePasswordRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.password_hash:
        raise HTTPException(
            status_code=400,
            detail="This account signs in with a provider. No password to change.",
        )
    if not verify_password(body.current_password, current_user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if len(body.new_password) < 8:
        raise HTTPException(status_code=422, detail="New password must be at least 8 characters.")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="New password must differ from the current one.")

    current_user.password_hash = hash_password(body.new_password)
    await db.commit()
    await db.refresh(current_user)
    return UserResponse(
        id=current_user.id, email=current_user.email, display_name=current_user.display_name,
        email_verified=current_user.email_verified, default_council_id=current_user.default_council_id,
        referral_code=current_user.referral_code, mfa_enabled=current_user.mfa_enabled,
        has_password=True,
    )

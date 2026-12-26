"""Authentication: JWT creation/verification, password hashing, FastAPI dependencies."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import bcrypt
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from .config import JWT_SECRET_KEY, JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_DAYS, ADMIN_EMAILS, OAUTH_STATE_TOKEN_EXPIRE_MINUTES
from .database import get_db

bearer_scheme = HTTPBearer(auto_error=False)


# ─── Passwords ────────────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    pw = password.encode("utf-8")[:72]
    return bcrypt.hashpw(pw, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    pw = plain.encode("utf-8")[:72]
    try:
        return bcrypt.checkpw(pw, hashed.encode("utf-8"))
    except ValueError:
        return False


# ─── JWT ──────────────────────────────────────────────────────────────────────

def create_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": user_id, "exp": expire, "type": "access"}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    return jwt.encode({"sub": user_id, "exp": expire, "type": "refresh"}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Optional[str]:
    """Returns user_id or None if invalid."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        # Only accept access tokens — reject mfa_challenge, email_verify, oauth_state, etc.
        if payload.get("type") != "access":
            return None
        return payload.get("sub")
    except jwt.InvalidTokenError:
        return None


def create_mfa_challenge_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=5)
    return jwt.encode(
        {"sub": user_id, "exp": expire, "type": "mfa_challenge"},
        JWT_SECRET_KEY, algorithm=JWT_ALGORITHM,
    )


def decode_mfa_challenge_token(token: str) -> Optional[str]:
    """Returns user_id only if the token is a valid mfa_challenge token."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "mfa_challenge":
            return None
        return payload.get("sub")
    except jwt.InvalidTokenError:
        return None


# Email verification tokens are 24h, purpose-scoped, and include the email so a
# subsequent email change invalidates outstanding links automatically.
EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS = 24


def create_email_verification_token(user_id: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS)
    return jwt.encode(
        {"sub": user_id, "email": email, "exp": expire, "type": "email_verify"},
        JWT_SECRET_KEY, algorithm=JWT_ALGORITHM,
    )


def decode_email_verification_token(token: str) -> Optional[dict]:
    """Returns the claim dict ({sub, email}) only for a valid email_verify token."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "email_verify":
            return None
        if not payload.get("sub") or not payload.get("email"):
            return None
        return {"sub": payload["sub"], "email": payload["email"]}
    except jwt.InvalidTokenError:
        return None


# ─── OAuth state tokens ──────────────────────────────────────────────────────

def create_oauth_state_token(provider: str, referral_code: str | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=OAUTH_STATE_TOKEN_EXPIRE_MINUTES)
    payload = {"type": "oauth_state", "provider": provider, "exp": expire}
    if referral_code:
        payload["ref"] = referral_code
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_oauth_state_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "oauth_state":
            return None
        return {"provider": payload.get("provider"), "ref": payload.get("ref")}
    except jwt.InvalidTokenError:
        return None


# ─── API Keys ─────────────────────────────────────────────────────────────────

def generate_api_key() -> tuple[str, str, str]:
    """Returns (raw_key, key_hash, key_prefix)."""
    raw = "lc_" + secrets.token_hex(20)
    key_hash = hashlib.sha256(raw.encode()).hexdigest()
    prefix = raw[:10]
    return raw, key_hash, prefix


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


# ─── FastAPI dependency ────────────────────────────────────────────────────────

async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    from .repositories.user_repo import UserRepository

    repo = UserRepository(db)
    token: Optional[str] = None

    if credentials:
        token = credentials.credentials

    # Fallback: check cookie
    if not token:
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    # API key path
    if token.startswith("lc_"):
        key_hash = hash_api_key(token)
        user = await repo.get_by_api_key_hash(key_hash)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
        return user

    # JWT path
    user_id = decode_token(token)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = await repo.get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return user


async def get_current_user_optional(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    """Same as get_current_user but returns None instead of raising 401."""
    try:
        return await get_current_user(request, credentials, db)
    except HTTPException:
        return None


async def require_admin(current_user = Depends(get_current_user)):
    """403 unless current user's email is in ADMIN_EMAILS (config-driven allowlist).
    Used to gate the benchmarks admin endpoints — no DB column, matches the
    env-driven gating already used for reCAPTCHA / cookie-secure flags."""
    if not ADMIN_EMAILS or current_user.email.lower() not in ADMIN_EMAILS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
    return current_user

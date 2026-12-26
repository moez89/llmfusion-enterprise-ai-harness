"""Shared cookie helpers for auth and OAuth routers."""

from fastapi import Response
from .auth import create_access_token, create_refresh_token
from .config import (
    COOKIE_SECURE, COOKIE_SAMESITE, COOKIE_DOMAIN,
    ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_DAYS,
)

_ACCESS_MAX_AGE = ACCESS_TOKEN_EXPIRE_MINUTES * 60
_REFRESH_MAX_AGE = REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60


def cookie_kwargs() -> dict:
    kw = {"httponly": True, "secure": COOKIE_SECURE, "samesite": COOKIE_SAMESITE}
    if COOKIE_DOMAIN:
        kw["domain"] = COOKIE_DOMAIN
    return kw


def set_auth_cookies(response: Response, user_id: str) -> tuple[str, str]:
    """Set auth cookies and return (access_token, refresh_token)."""
    access_token = create_access_token(user_id)
    refresh_token = create_refresh_token(user_id)
    kw = cookie_kwargs()
    response.set_cookie("access_token", access_token, max_age=_ACCESS_MAX_AGE, **kw)
    response.set_cookie("refresh_token", refresh_token, max_age=_REFRESH_MAX_AGE, **kw)
    return access_token, refresh_token

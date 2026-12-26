"""OAuth provider integrations: Google and GitHub Authorization Code flows."""

from urllib.parse import urlencode

import httpx

from .config import (
    GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET,
    GITHUB_OAUTH_CLIENT_ID, GITHUB_OAUTH_CLIENT_SECRET,
    FRONTEND_URL,
)

GOOGLE_REDIRECT_URI = f"{FRONTEND_URL.rstrip('/')}/auth/google/callback"
GITHUB_REDIRECT_URI = f"{FRONTEND_URL.rstrip('/')}/auth/github/callback"

# ─── Google ──────────────────────────────────────────────────────────────────

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


def google_get_authorization_url(state: str) -> str:
    params = {
        "client_id": GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def google_exchange_code(code: str) -> dict | None:
    """Exchange auth code for tokens, then fetch user info.
    Returns {sub, email, email_verified, name, picture} or None on failure."""
    async with httpx.AsyncClient(timeout=15) as client:
        token_res = await client.post(GOOGLE_TOKEN_URL, data={
            "client_id": GOOGLE_OAUTH_CLIENT_ID,
            "client_secret": GOOGLE_OAUTH_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": GOOGLE_REDIRECT_URI,
        })
        if token_res.status_code != 200:
            return None
        tokens = token_res.json()
        access_token = tokens.get("access_token")
        if not access_token:
            return None

        user_res = await client.get(GOOGLE_USERINFO_URL, headers={
            "Authorization": f"Bearer {access_token}",
        })
        if user_res.status_code != 200:
            return None
        return user_res.json()


# ─── GitHub ──────────────────────────────────────────────────────────────────

GITHUB_AUTH_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"


def github_get_authorization_url(state: str) -> str:
    params = {
        "client_id": GITHUB_OAUTH_CLIENT_ID,
        "redirect_uri": GITHUB_REDIRECT_URI,
        "scope": "user:email",
        "state": state,
    }
    return f"{GITHUB_AUTH_URL}?{urlencode(params)}"


async def github_exchange_code(code: str) -> dict | None:
    """Exchange auth code for tokens, fetch user info + primary verified email.
    Returns {id, email, email_verified, name, avatar_url, login} or None on failure."""
    async with httpx.AsyncClient(timeout=15) as client:
        token_res = await client.post(GITHUB_TOKEN_URL, data={
            "client_id": GITHUB_OAUTH_CLIENT_ID,
            "client_secret": GITHUB_OAUTH_CLIENT_SECRET,
            "code": code,
            "redirect_uri": GITHUB_REDIRECT_URI,
        }, headers={"Accept": "application/json"})
        if token_res.status_code != 200:
            return None
        tokens = token_res.json()
        access_token = tokens.get("access_token")
        if not access_token:
            return None

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
        }
        user_res = await client.get(GITHUB_USER_URL, headers=headers)
        if user_res.status_code != 200:
            return None
        user_data = user_res.json()

        email = user_data.get("email")
        email_verified = False

        emails_res = await client.get(GITHUB_EMAILS_URL, headers=headers)
        if emails_res.status_code == 200:
            for e in emails_res.json():
                if e.get("primary") and e.get("verified"):
                    email = e["email"]
                    email_verified = True
                    break

        return {
            "id": str(user_data.get("id", "")),
            "email": email,
            "email_verified": email_verified,
            "name": user_data.get("name"),
            "avatar_url": user_data.get("avatar_url"),
            "login": user_data.get("login"),
        }

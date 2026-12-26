"""GitHub App helpers for the private-repo Code Review connect.

A GitHub App is more trustworthy than an OAuth App: the consent screen shows the
app (owned by the LLM Fusion org), the user grants **read-only Contents** on
**only the repos they pick**, and we never store a long-lived token. Instead we
store the `installation_id` and mint short-lived (1-hour) installation tokens on
demand, signed with the app's private key.

Connect flow:
1. `install_url(make_state(user_id))` → send the browser to GitHub's install page.
2. After install GitHub redirects to the app's Setup URL with
   `installation_id` + `state`.
3. `verify_state(state)` recovers the user id; we store the installation.
4. `create_installation_token(installation_id)` mints a token to list/clone repos.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import httpx
import jwt

from .config import (
    GITHUB_APP_ID, GITHUB_APP_SLUG, GITHUB_APP_PRIVATE_KEY,
    JWT_SECRET_KEY, JWT_ALGORITHM,
)

API_BASE = "https://api.github.com"
STATE_TTL_MINUTES = 10


def is_configured() -> bool:
    return bool(GITHUB_APP_ID and GITHUB_APP_SLUG and GITHUB_APP_PRIVATE_KEY)


def _private_key() -> str:
    # Env vars often carry the PEM with escaped newlines; restore real ones.
    key = GITHUB_APP_PRIVATE_KEY or ""
    if "\\n" in key and "-----BEGIN" in key:
        key = key.replace("\\n", "\n")
    return key


def _app_jwt() -> str:
    """Short-lived JWT authenticating AS THE APP (RS256, app private key)."""
    now = int(time.time())
    payload = {"iat": now - 60, "exp": now + 9 * 60, "iss": GITHUB_APP_ID}
    return jwt.encode(payload, _private_key(), algorithm="RS256")


# ─── State (CSRF) ────────────────────────────────────────────────────────────
def make_state(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=STATE_TTL_MINUTES)
    return jwt.encode(
        {"sub": user_id, "exp": expire, "type": "github_app"},
        JWT_SECRET_KEY, algorithm=JWT_ALGORITHM,
    )


def verify_state(state: str) -> str | None:
    try:
        payload = jwt.decode(state, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != "github_app":
        return None
    return payload.get("sub")


def install_url(state: str) -> str:
    return f"https://github.com/apps/{GITHUB_APP_SLUG}/installations/new?state={state}"


# ─── App / installation API ──────────────────────────────────────────────────
def _app_headers() -> dict:
    return {
        "Authorization": f"Bearer {_app_jwt()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _token_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


async def get_installation_account(installation_id: str) -> tuple[str, str] | None:
    """Return (account_login, account_type) for an installation, or None."""
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(
            f"{API_BASE}/app/installations/{installation_id}", headers=_app_headers()
        )
        if resp.status_code != 200:
            return None
        account = resp.json().get("account") or {}
        login = account.get("login")
        if not login:
            return None
        return login, account.get("type", "User")


async def create_installation_token(installation_id: str) -> str | None:
    """Mint a 1-hour installation access token scoped to the installation."""
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            f"{API_BASE}/app/installations/{installation_id}/access_tokens",
            headers=_app_headers(),
        )
        if resp.status_code not in (200, 201):
            return None
        return resp.json().get("token")


async def list_installation_repos(installation_id: str, max_repos: int = 300) -> list[dict]:
    """List the repositories this installation can access, newest first."""
    token = await create_installation_token(installation_id)
    if not token:
        return []
    out: list[dict] = []
    async with httpx.AsyncClient(timeout=20) as client:
        page = 1
        while len(out) < max_repos and page <= 5:
            resp = await client.get(
                f"{API_BASE}/installation/repositories",
                headers=_token_headers(token),
                params={"per_page": 100, "page": page},
            )
            if resp.status_code != 200:
                break
            repos = resp.json().get("repositories", [])
            if not repos:
                break
            for r in repos:
                out.append({
                    "full_name": r.get("full_name"),
                    "name": r.get("name"),
                    "private": r.get("private", False),
                    "default_branch": r.get("default_branch"),
                    "language": r.get("language"),
                    "updated_at": r.get("updated_at"),
                })
            page += 1
    # Newest first (the installation endpoint isn't sorted).
    out.sort(key=lambda r: r.get("updated_at") or "", reverse=True)
    return out[:max_repos]

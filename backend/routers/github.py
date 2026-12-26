"""GitHub App connect endpoints (for private-repo Code Review).

- GET    /api/github/status      → {configured, connected, login}
- GET    /api/github/authorize   → {url}  (frontend redirects to GitHub's install page)
- GET    /api/github/setup       → GitHub's post-install redirect; records the installation
- GET    /api/github/repos       → repositories the installation can access
- DELETE /api/github/disconnect  → forget the installation locally

We never store a GitHub token — only the installation id; tokens are minted
on demand in github_app.
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user
from ..database import get_db
from ..models.github_connection import GitHubConnection
from ..config import FRONTEND_URL
from .. import github_app as gh

router = APIRouter(prefix="/api/github", tags=["github"])


async def _get_connection(db: AsyncSession, user_id: str) -> GitHubConnection | None:
    result = await db.execute(
        select(GitHubConnection).where(GitHubConnection.user_id == user_id)
    )
    return result.scalar_one_or_none()


@router.get("/status")
async def github_status(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    conn = await _get_connection(db, current_user.id)
    return {
        "configured": gh.is_configured(),
        "connected": conn is not None,
        "login": conn.github_account if conn else None,
    }


@router.get("/authorize")
async def github_authorize(current_user=Depends(get_current_user)):
    if not gh.is_configured():
        raise HTTPException(status_code=503, detail="GitHub integration is not configured.")
    state = gh.make_state(current_user.id)
    return {"url": gh.install_url(state)}


@router.get("/setup")
async def github_setup(
    installation_id: str | None = None,
    state: str | None = None,
    setup_action: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """GitHub redirects here after the user installs/updates the app. The signed
    `state` (set on the install link) carries the user id — no bearer auth."""
    target_ok = f"{FRONTEND_URL}/app/code-review?github=connected"
    target_err = f"{FRONTEND_URL}/app/code-review?github=error"

    if not gh.is_configured() or not installation_id or not state:
        return RedirectResponse(target_err)

    user_id = gh.verify_state(state)
    if not user_id:
        return RedirectResponse(target_err)

    account = await gh.get_installation_account(installation_id)
    if account is None:
        return RedirectResponse(target_err)
    login, account_type = account

    conn = await _get_connection(db, user_id)
    if conn is None:
        conn = GitHubConnection(
            user_id=user_id, installation_id=str(installation_id),
            github_account=login, account_type=account_type,
        )
        db.add(conn)
    else:
        conn.installation_id = str(installation_id)
        conn.github_account = login
        conn.account_type = account_type
    await db.flush()
    return RedirectResponse(target_ok)


@router.get("/repos")
async def github_repos(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    conn = await _get_connection(db, current_user.id)
    if conn is None:
        raise HTTPException(status_code=400, detail="GitHub is not connected.")
    repos = await gh.list_installation_repos(conn.installation_id)
    return {"login": conn.github_account, "repos": repos}


@router.delete("/disconnect", status_code=204)
async def github_disconnect(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    conn = await _get_connection(db, current_user.id)
    if conn is not None:
        await db.delete(conn)
        await db.flush()
    return None

"""Code Review endpoints (auth-scoped, DB-backed).

Flow:
- POST /api/code-reviews/ingest-url   {git_url}      → clone + pack a public repo
- POST /api/code-reviews/ingest-zip   (multipart)    → unzip + pack an upload
- POST /api/code-reviews/{id}/run/stream {focus, council_id, level} → SSE council run
- POST /api/code-reviews/{id}/run                    → non-streaming run (parity/tests)
- GET  /api/code-reviews            → list the user's reviews
- GET  /api/code-reviews/{id}       → full detail
- GET  /api/code-reviews/{id}/export → Markdown report download

Reuses the council's plan-gating (`authorize_query`/`record_usage`) and the
chat router's council resolution (`_get_council_models`).
"""

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from types import SimpleNamespace

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db, AsyncSessionLocal
from ..auth import get_current_user
from ..repositories.code_review_repo import (
    CodeReviewRepository, serialize_full, serialize_ingest,
)
from ..repositories.user_repo import UserRepository
from ..code_review import run_code_review, resolve_level
from ..repo_ingest import (
    clone_repo, extract_zip, pack_repo, cleanup, IngestError,
    MAX_UPLOAD_BYTES, HIGH_CHAR_BUDGET,
)
from ..usage import authorize_query, record_usage
from ..models.github_connection import GitHubConnection
from .. import github_app as gh
from .conversations import _get_council_models
from sqlalchemy import select

router = APIRouter(prefix="/api/code-reviews", tags=["code-review"])

# Track in-flight background runs keyed by review id. A retry from the
# frontend (or a second tab) finds the existing task and observes it
# instead of double-launching the council and double-charging the user.
_IN_FLIGHT: dict[str, asyncio.Task] = {}


# ─── Ingest ──────────────────────────────────────────────────────────────
class IngestUrlRequest(BaseModel):
    git_url: str


def _title_from_url(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    slug = re.sub(r"\.git$", "", slug)
    return slug[:80] or "Code review"


@router.post("/ingest-url")
async def ingest_url(
    request: IngestUrlRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    path = None
    try:
        path = await clone_repo(request.git_url)
        packed = pack_repo(path, HIGH_CHAR_BUDGET)
    except IngestError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        if path:
            cleanup(path)

    repo = CodeReviewRepository(db)
    review = await repo.create_ingested(
        user_id=current_user.id,
        source="url",
        repo_ref=request.git_url.strip(),
        title=_title_from_url(request.git_url),
        packed=packed,
    )
    return serialize_ingest(review)


@router.post("/ingest-zip")
async def ingest_zip(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Archive too large (limit 50 MB).")
    path = None
    try:
        path = extract_zip(data)
        packed = pack_repo(path, HIGH_CHAR_BUDGET)
    except IngestError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        if path:
            cleanup(path)

    filename = file.filename or "upload.zip"
    title = re.sub(r"\.zip$", "", filename, flags=re.I)[:80] or "Code review"
    repo = CodeReviewRepository(db)
    review = await repo.create_ingested(
        user_id=current_user.id,
        source="zip",
        repo_ref=filename,
        title=title,
        packed=packed,
    )
    return serialize_ingest(review)


class IngestGitHubRequest(BaseModel):
    full_name: str  # "owner/repo"


@router.post("/ingest-github")
async def ingest_github(
    request: IngestGitHubRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Ingest one of the connected user's repos (works for PRIVATE repos)."""
    result = await db.execute(
        select(GitHubConnection).where(GitHubConnection.user_id == current_user.id)
    )
    conn = result.scalar_one_or_none()
    if conn is None:
        raise HTTPException(status_code=400, detail="Connect your GitHub account first.")

    full_name = request.full_name.strip().strip("/")
    if full_name.count("/") != 1:
        raise HTTPException(status_code=400, detail="Expected a repository in 'owner/repo' form.")

    token = await gh.create_installation_token(conn.installation_id)
    if not token:
        raise HTTPException(status_code=400, detail="Lost access to GitHub — please reconnect.")
    git_url = f"https://github.com/{full_name}.git"
    path = None
    try:
        path = await clone_repo(git_url, token=token)
        packed = pack_repo(path, HIGH_CHAR_BUDGET)
    except IngestError as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        if path:
            cleanup(path)

    repo = CodeReviewRepository(db)
    review = await repo.create_ingested(
        user_id=current_user.id,
        source="github",
        repo_ref=full_name,
        title=full_name.split("/")[-1][:80] or "Code review",
        packed=packed,
    )
    return serialize_ingest(review)


# ─── Run ─────────────────────────────────────────────────────────────────
class RunRequest(BaseModel):
    focus: str | None = None
    council_id: str | None = None
    level: str = "medium"


async def _run_and_persist(review, request: RunRequest, current_user, db: AsyncSession):
    """Shared run path: resolve council, run the review, charge, persist."""
    # Snapshot the user identity BEFORE the multi-minute LLM run. SQLAlchemy
    # can detach the ORM instance from `db` during that window (idle connection
    # cycled by the pool / pg-side timeout), and record_usage's user.id access
    # would then raise DetachedInstanceError. A plain SimpleNamespace has no
    # session dependency.
    user_ref = SimpleNamespace(id=current_user.id)
    council_models, chairman_model = await _get_council_models(request.council_id, db, current_user)
    level = resolve_level(request.level)

    stage1, stage2, stage3, metadata = await run_code_review(
        review.tree or "", review.packed_code or "", request.focus,
        council_models, chairman_model, level, packed_truncated=review.truncated,
    )

    total_cost_usd = metadata.pop("total_cost_usd", 0.0)
    charge_cents = await record_usage(
        db, user_ref, total_cost_usd,
        models_used=council_models + [chairman_model],
        conversation_id=None, council_id=request.council_id, source="code-review",
    )

    repo = CodeReviewRepository(db)
    await repo.save_run(
        review, request.council_id, level, request.focus,
        stage1, stage2, stage3, metadata, charge_cents,
    )
    return stage1, stage2, stage3, metadata


def _user_safe_error(exc: Exception) -> str:
    """Map a run failure to a message safe to persist and show to the user.

    The raw exception is still captured to Sentry/logs for debugging (see
    `_background_run`); only this sanitized string lands in `error_message`,
    which is streamed over SSE and returned by the list/detail endpoints.
    Author-written 4xx details are actionable and safe to pass through;
    transient provider issues get a retry hint; everything else stays generic
    so internal detail (provider SDK errors, DB messages, hostnames) never
    reaches the client.
    """
    if isinstance(exc, HTTPException):
        # App-raised HTTP errors: 4xx details are author-written and safe to
        # show; 5xx are internal and stay generic. These don't go through the
        # provider-retryable check — HTTPException.status_code is the response
        # code we intend to return, not a provider's response status.
        if exc.status_code < 500:
            return str(exc.detail)
        return "The review failed. Please try again."
    from ..llm_client import _is_retryable_error
    if _is_retryable_error(exc):
        return "A model provider was temporarily unavailable. Please try again."
    return "The review failed. Please try again."


async def _background_run(review_id: str, user_id: str, request: RunRequest) -> None:
    """Run a review in a session that isn't tied to the request lifecycle.

    The SSE response can be cancelled (Railway proxy ~5 min, client closes
    the tab) and that used to silently kill `_run_and_persist` mid-commit
    because it shared the request-scoped session. Owning a fresh session
    here means the result lands in the DB no matter what the HTTP client
    does, and a polling fallback can pick it up.
    """
    async with AsyncSessionLocal() as bg_db:
        repo = CodeReviewRepository(bg_db)
        try:
            review = await repo.get_by_id(review_id, user_id)
            user = await UserRepository(bg_db).get_by_id(user_id)
            if review is None or user is None:
                # Row was deleted or user gone — nothing to mark.
                return
            await _run_and_persist(review, request, user, bg_db)
            await bg_db.commit()
        except Exception as exc:
            await bg_db.rollback()
            mark_failed_exc: Exception | None = None
            try:
                await repo.mark_failed(review_id, user_id, _user_safe_error(exc))
                await bg_db.commit()
            except Exception as inner:
                await bg_db.rollback()
                mark_failed_exc = inner
            # Best-effort observability — don't let a Sentry hiccup mask the
            # original failure.
            try:
                from ..llm_client import _capture_llm_exception
                _capture_llm_exception(exc, model="-", provider="-", kind="code_review")
            except Exception:
                pass
            # A nested mark_failed failure leaves the row pinned to `running`
            # until the next worker boot (startup sweep flips it to `failed`).
            # Make that explicit in logs + Sentry so we can react before users
            # do — silently swallowing this was the issue Seer flagged on PR.
            if mark_failed_exc is not None:
                logger.exception(
                    "code_review.background_run: failed to record failure for "
                    "review_id=%s (original=%r, mark_failed=%r)",
                    review_id, exc, mark_failed_exc,
                )
                try:
                    from ..llm_client import _capture_llm_exception
                    _capture_llm_exception(
                        mark_failed_exc, model="-", provider="-",
                        kind="code_review_mark_failed",
                    )
                except Exception:
                    pass


def _launch_background_run(review_id: str, user_id: str, payload: RunRequest) -> asyncio.Task:
    """Schedule a background run, deduplicated by review id."""
    existing = _IN_FLIGHT.get(review_id)
    if existing is not None and not existing.done():
        return existing
    task = asyncio.create_task(_background_run(review_id, user_id, payload))
    _IN_FLIGHT[review_id] = task

    def _cleanup(_t: asyncio.Task) -> None:
        if _IN_FLIGHT.get(review_id) is _t:
            _IN_FLIGHT.pop(review_id, None)

    task.add_done_callback(_cleanup)
    return task


@router.post("/{review_id}/run")
async def run_review(
    review_id: str,
    request: RunRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = CodeReviewRepository(db)
    review = await repo.get_by_id(review_id, current_user.id)
    if review is None:
        raise HTTPException(status_code=404, detail="Code review not found")

    await authorize_query(db, current_user)
    stage1, stage2, stage3, metadata = await _run_and_persist(review, request, current_user, db)
    return {"stage1": stage1, "stage2": stage2, "stage3": stage3, "metadata": metadata}


@router.post("/{review_id}/run/stream")
async def run_review_stream(
    review_id: str,
    request: RunRequest,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Launch the run in the background and return an SSE *observer* stream.

    The work no longer lives inside the response generator. We:
      1. flip the row to `running` so the history list shows it immediately,
      2. schedule a background task that owns its own DB session, and
      3. stream status updates by polling the DB row. If the client
         disconnects (Railway proxy ~5 min), the background task keeps
         going and persists the result; the frontend's polling fallback
         picks it up on the next `GET /api/code-reviews/{id}`.
    """
    repo = CodeReviewRepository(db)
    review = await repo.get_by_id(review_id, current_user.id)
    if review is None:
        raise HTTPException(status_code=404, detail="Code review not found")

    await authorize_query(db, current_user)

    await repo.mark_running(review_id, current_user.id)
    await db.commit()

    user_id = current_user.id
    _launch_background_run(review_id, user_id, request)

    async def event_generator():
        yield f"data: {json.dumps({'type': 'review_start'})}\n\n"
        # Poll the DB row until terminal. A short interval (3s) keeps
        # completion latency low; the heartbeats between polls keep
        # intermediate proxies from closing the connection.
        poll_seconds = 3.0
        heartbeat_every = 15.0
        elapsed_since_heartbeat = 0.0
        try:
            while True:
                await asyncio.sleep(poll_seconds)
                elapsed_since_heartbeat += poll_seconds

                async with AsyncSessionLocal() as poll_db:
                    poll_repo = CodeReviewRepository(poll_db)
                    row = await poll_repo.get_by_id(review_id, user_id)
                if row is None:
                    yield f"data: {json.dumps({'type': 'error', 'message': 'Review disappeared'})}\n\n"
                    return

                if row.status == "reviewed":
                    yield f"data: {json.dumps({'type': 'review_complete', 'stage1': row.stage1, 'stage2': row.stage2, 'stage3': row.stage3, 'metadata': row.metadata_})}\n\n"
                    return
                if row.status == "failed":
                    yield f"data: {json.dumps({'type': 'error', 'message': row.error_message or 'The review failed.'})}\n\n"
                    return

                if elapsed_since_heartbeat >= heartbeat_every:
                    yield ": heartbeat\n\n"
                    elapsed_since_heartbeat = 0.0
        except asyncio.CancelledError:
            # Client disconnected. The background task keeps running; the
            # frontend's polling fallback will pick up the result.
            return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


# ─── Read / export ─────────────────────────────────────────────────────────────
@router.get("")
async def list_reviews(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = CodeReviewRepository(db)
    return await repo.list_for_user(current_user.id)


@router.get("/{review_id}")
async def get_review(review_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = CodeReviewRepository(db)
    review = await repo.get_by_id(review_id, current_user.id)
    if review is None:
        raise HTTPException(status_code=404, detail="Code review not found")
    return serialize_full(review)


@router.get("/{review_id}/export")
async def export_review(review_id: str, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    repo = CodeReviewRepository(db)
    review = await repo.get_by_id(review_id, current_user.id)
    if review is None:
        raise HTTPException(status_code=404, detail="Code review not found")
    body = _render_review_markdown(review)
    label = _safe_filename(_repo_label(review))
    ts_src = review.created_at or datetime.now(timezone.utc)
    ts = ts_src.strftime("%Y%m%d-%H%M%S")
    filename = f"LLM-Fusion-Code-Review-{label}-{ts}.md"
    return Response(
        content=body,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-._") or "review"
    return cleaned[:80]


def _repo_label(review) -> str:
    """Friendly source label for the download filename.

    For git URLs we want the repo name (`owner/repo.git` → `repo`); for zip
    uploads we want the filename without its extension. Both are passed
    through ``_safe_filename`` by the caller, so anything unusual gets
    sanitised to ASCII before it hits the Content-Disposition header.
    """
    ref = (review.repo_ref or "").strip()
    if not ref:
        return "review"
    if review.source == "url":
        tail = ref.rstrip("/").split("/")[-1]
        return tail[:-4] if tail.endswith(".git") else (tail or "review")
    # zip / upload — strip extension
    base = ref.rsplit(".", 1)[0]
    return base or "review"


def _render_review_markdown(review) -> str:
    lines: list[str] = [f"# Code Review — {review.title}", ""]
    meta = [f"Source: `{review.repo_ref}`", f"Files reviewed: {review.file_count}"]
    if review.capability_level:
        meta.append(f"Depth: {review.capability_level}")
    if review.languages:
        meta.append("Languages: " + ", ".join(review.languages))
    lines.append(" · ".join(meta))
    lines.append("")
    lines.append("---")
    lines.append("")

    stage3 = review.stage3 or {}
    if stage3:
        lines.append(f"## Final review report ({stage3.get('model', 'chairman')})")
        lines.append("")
        lines.append(stage3.get("response", "") or "")
        lines.append("")

    stage1 = review.stage1 or []
    if stage1:
        lines.append("## Individual reviews")
        lines.append("")
        for item in stage1:
            lines.append(f"### {item.get('model', 'reviewer')}")
            lines.append("")
            lines.append(item.get("response", "") or "")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"

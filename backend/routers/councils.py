"""Council CRUD endpoints and available models proxy."""

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, field_validator, model_validator
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from ..database import get_db
from ..auth import get_current_user
from ..models.council import Council, UserCouncilArchive
from ..config import OPENROUTER_API_KEY, OPENROUTER_API_URL

router = APIRouter(tags=["councils"])

MAX_MEMBER_MODELS = 12
MAX_COUNCILS_PER_USER = 20


# ─── Schemas ──────────────────────────────────────────────────────────────────

class CouncilCreate(BaseModel):
    name: str
    description: str | None = None
    member_models: list[str]
    chairman_model: str

    @field_validator("member_models")
    @classmethod
    def validate_members(cls, v):
        if not v:
            raise ValueError("At least one council member is required")
        if len(v) > MAX_MEMBER_MODELS:
            raise ValueError(f"Maximum {MAX_MEMBER_MODELS} council members allowed")
        if len(set(v)) != len(v):
            raise ValueError("Duplicate models are not allowed")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Name cannot be empty")
        if len(v) > 100:
            raise ValueError("Name must be 100 characters or less")
        return v

    @model_validator(mode="after")
    def chairman_not_in_members(self):
        if self.chairman_model in self.member_models:
            raise ValueError("Chairman cannot also be a council member")
        return self


class CouncilUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    member_models: list[str] | None = None
    chairman_model: str | None = None


class CouncilResponse(BaseModel):
    id: str
    name: str
    description: str | None
    member_models: list[str]
    chairman_model: str
    is_template: bool
    template_slug: str | None
    is_owner: bool
    is_archived: bool = False


def council_to_response(council: Council, user_id: str, archived_ids: set[str] | None = None) -> CouncilResponse:
    return CouncilResponse(
        id=council.id,
        name=council.name,
        description=council.description,
        member_models=council.member_models,
        chairman_model=council.chairman_model,
        is_template=council.is_template,
        template_slug=council.template_slug,
        is_owner=(council.user_id == user_id),
        is_archived=(council.id in archived_ids) if archived_ids else False,
    )


async def get_archived_ids(db: AsyncSession, user_id: str) -> set[str]:
    """Council ids the current user has archived (covers both templates and
    their own councils — archive is a per-user UI signal, not an ownership change)."""
    result = await db.execute(
        select(UserCouncilArchive.council_id).where(UserCouncilArchive.user_id == user_id)
    )
    return {row[0] for row in result.all()}


# ─── Routes ───────────────────────────────────────────────────────────────────

@router.get("/api/councils/templates")
async def list_templates(db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(Council).where(Council.is_template == True).order_by(Council.name))
    councils = result.scalars().all()
    archived_ids = await get_archived_ids(db, current_user.id)
    return [council_to_response(c, current_user.id, archived_ids) for c in councils]


@router.get("/api/councils")
async def list_councils(
    include_archived: bool = Query(False, description="Include councils the user has archived"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await db.execute(
        select(Council)
        .where((Council.user_id == current_user.id) | (Council.is_template == True))
        .order_by(Council.is_template.desc(), Council.name)
    )
    councils = result.scalars().all()
    archived_ids = await get_archived_ids(db, current_user.id)
    if not include_archived:
        councils = [c for c in councils if c.id not in archived_ids]
    return [council_to_response(c, current_user.id, archived_ids) for c in councils]


@router.post("/api/councils", status_code=status.HTTP_201_CREATED)
async def create_council(body: CouncilCreate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    # Check limit
    count_result = await db.execute(
        select(Council).where(Council.user_id == current_user.id)
    )
    if len(count_result.scalars().all()) >= MAX_COUNCILS_PER_USER:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_COUNCILS_PER_USER} custom councils allowed")

    await assert_models_valid(body.member_models, body.chairman_model)

    council = Council(
        user_id=current_user.id,
        name=body.name,
        description=body.description,
        member_models=body.member_models,
        chairman_model=body.chairman_model,
        is_template=False,
    )
    db.add(council)
    await db.flush()
    await db.refresh(council)
    return council_to_response(council, current_user.id)


@router.get("/api/councils/{council_id}")
async def get_council(council_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    if not council.is_template and council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    return council_to_response(council, current_user.id)


@router.put("/api/councils/{council_id}")
async def update_council(council_id: str, body: CouncilUpdate, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    # Out-of-the-box templates are read-only. Users fork via /duplicate to get
    # an editable personal copy.
    if council.is_template:
        raise HTTPException(
            status_code=403,
            detail="Built-in councils can't be edited. Duplicate it first to make changes.",
        )
    if council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot edit this council")

    if body.name is not None:
        council.name = body.name.strip()
    if body.description is not None:
        council.description = body.description
    if body.member_models is not None:
        if len(body.member_models) > MAX_MEMBER_MODELS:
            raise HTTPException(status_code=400, detail=f"Maximum {MAX_MEMBER_MODELS} members")
        council.member_models = body.member_models
    if body.chairman_model is not None:
        council.chairman_model = body.chairman_model

    if council.chairman_model in council.member_models:
        raise HTTPException(status_code=400, detail="Chairman cannot also be a council member")

    await assert_models_valid(council.member_models, council.chairman_model)

    await db.flush()
    return council_to_response(council, current_user.id)


@router.delete("/api/councils/{council_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_council(council_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    # Built-in templates can't be deleted — only archived per-user. This keeps
    # the shared row intact so other users still see it, and gives the user
    # the same "out of my way" outcome via the archive endpoint.
    if council.is_template:
        raise HTTPException(
            status_code=403,
            detail="Built-in councils can't be deleted. Archive it instead to hide it from your list.",
        )
    if council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot delete this council")

    # Never let the user delete their last visible council. Counting only what's
    # visible (mirrors the archive check) prevents the edge case where a user
    # has archived everything else and deleting this would leave zero options.
    if await visible_council_count(db, current_user.id) <= 1:
        raise HTTPException(status_code=400, detail="You must keep at least one council visible")

    # If this was the user's default, clear it so we don't dangle a stale reference.
    if current_user.default_council_id == council.id:
        current_user.default_council_id = None
        db.add(current_user)

    await db.delete(council)


# ─── Archive / unarchive (per-user) ──────────────────────────────────────────

async def visible_council_count(db: AsyncSession, user_id: str) -> int:
    """How many councils the user can see in their picker right now (templates +
    their own, minus archived). Used to enforce the at-least-one invariant."""
    result = await db.execute(
        select(Council.id).where((Council.user_id == user_id) | (Council.is_template == True))
    )
    all_ids = {row[0] for row in result.all()}
    archived = await get_archived_ids(db, user_id)
    return len(all_ids - archived)


@router.post("/api/councils/{council_id}/archive", status_code=status.HTTP_204_NO_CONTENT)
async def archive_council(council_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    """Hide a council from the user's lists. Works for both templates (cosmetic
    per-user signal) and the user's own councils (same UX, same plumbing)."""
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        raise HTTPException(status_code=404, detail="Council not found")
    if not council.is_template and council.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot archive this council")

    # At-least-one invariant: archiving must leave a visible council behind.
    if await visible_council_count(db, current_user.id) <= 1:
        raise HTTPException(status_code=400, detail="You must keep at least one council visible")

    # Idempotent: don't error if already archived.
    existing = await db.execute(
        select(UserCouncilArchive).where(
            UserCouncilArchive.user_id == current_user.id,
            UserCouncilArchive.council_id == council_id,
        )
    )
    if existing.scalar_one_or_none() is None:
        db.add(UserCouncilArchive(user_id=current_user.id, council_id=council_id))

    # Drop the default if it's now hidden, so chat falls through to the picker.
    if current_user.default_council_id == council_id:
        current_user.default_council_id = None
        db.add(current_user)


@router.delete("/api/councils/{council_id}/archive", status_code=status.HTTP_204_NO_CONTENT)
async def unarchive_council(council_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    """Restore an archived council to the user's lists."""
    await db.execute(
        delete(UserCouncilArchive).where(
            UserCouncilArchive.user_id == current_user.id,
            UserCouncilArchive.council_id == council_id,
        )
    )


# ─── Duplicate (template → personal editable copy) ───────────────────────────

@router.post("/api/councils/{council_id}/duplicate", status_code=status.HTTP_201_CREATED)
async def duplicate_council(council_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    """Fork a council into a personal editable copy. Primary use is duplicating
    a built-in template (which can't be edited directly), but also works for
    duplicating one of the user's own councils."""
    result = await db.execute(select(Council).where(Council.id == council_id))
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Council not found")
    # User can duplicate any template, or any of their own councils.
    if not source.is_template and source.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot duplicate this council")

    # Enforce per-user limit on personal councils.
    count_result = await db.execute(
        select(Council).where(Council.user_id == current_user.id)
    )
    if len(count_result.scalars().all()) >= MAX_COUNCILS_PER_USER:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_COUNCILS_PER_USER} custom councils allowed")

    # 100-char name cap matches the column. Use a "Copy" suffix to disambiguate.
    new_name = f"{source.name} Copy"
    if len(new_name) > 100:
        new_name = new_name[:100]

    copy = Council(
        user_id=current_user.id,
        name=new_name,
        description=source.description,
        member_models=list(source.member_models),
        chairman_model=source.chairman_model,
        is_template=False,
    )
    db.add(copy)
    await db.flush()
    await db.refresh(copy)
    return council_to_response(copy, current_user.id, await get_archived_ids(db, current_user.id))


# ─── Available models ─────────────────────────────────────────────────────────

_models_cache: dict = {"data": None, "fetched_at": 0}


async def get_models_payload() -> dict:
    """Fetch OpenRouter's model catalogue (cached 1h). On failure returns the
    curated fallback flagged with `_fallback` so callers can tell it isn't the
    authoritative live list (and skip strict validation)."""
    import time
    if _models_cache["data"] and time.time() - _models_cache["fetched_at"] < 3600:
        return _models_cache["data"]

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://openrouter.ai/api/v1/models",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            )
            resp.raise_for_status()
            raw = resp.json()
    except Exception:
        return {"models": _FALLBACK_MODELS, "_fallback": True}

    models = [
        {
            "id": m["id"],
            "name": m.get("name", m["id"]),
            "context_length": m.get("context_length"),
            "pricing": m.get("pricing", {}),
            "supports_images": "image" in (m.get("architecture") or {}).get("input_modalities", []),
            "supports_reasoning": bool(
                {"reasoning", "include_reasoning"} & set(m.get("supported_parameters") or [])
            ),
        }
        for m in raw.get("data", [])
        if m.get("id")
    ]
    models.sort(key=lambda m: m["name"].lower())

    result = {"models": models}
    _models_cache["data"] = result
    _models_cache["fetched_at"] = time.time()
    return result


# Provider families whose models take an OpenAI-style effort dial — the
# "Effort high" toggle. Every other reasoning-capable model (extended thinking
# / thinking budgets) belongs to the "Reasoning high" toggle. Both translate
# to the same OpenRouter `reasoning: {effort}` parameter; the split only
# decides which council members each toggle applies to.
EFFORT_FAMILY_PREFIXES = ("openai/", "x-ai/")


def _normalize_model_id(model_id: str) -> str:
    # OpenRouter lists "…-latest" aliases as ~id; capability lookups use the
    # stripped form (same convention as valid_model_ids).
    return model_id.lstrip("~")


async def compute_effort_by_model(
    models: list[str],
    reasoning_high: bool,
    effort_high: bool,
) -> dict[str, str]:
    """Resolve the user's effort toggles to a per-model effort map ("high").

    Model-aware by design: a toggle only applies to council members in its
    family, and only when the live catalogue says the model supports
    OpenRouter's `reasoning` parameter. When the catalogue is unreachable we
    fail open — OpenRouter silently drops the field on unsupported models, so
    the worst case is a no-op, not a failed call.
    """
    if not (reasoning_high or effort_high):
        return {}
    supports: dict[str, bool] | None = None
    payload = await get_models_payload()
    if not payload.get("_fallback"):
        supports = {
            _normalize_model_id(m["id"]): bool(m.get("supports_reasoning"))
            for m in payload.get("models", [])
            if m.get("id")
        }
    effort_by_model: dict[str, str] = {}
    for model in dict.fromkeys(models):  # dedupe, preserve order
        mid = _normalize_model_id(model)
        toggled = effort_high if mid.startswith(EFFORT_FAMILY_PREFIXES) else reasoning_high
        if not toggled:
            continue
        if supports is not None and not supports.get(mid, False):
            continue
        effort_by_model[model] = "high"
    return effort_by_model


async def valid_model_ids() -> set[str] | None:
    """Callable OpenRouter model ids (both raw and `~`-alias-stripped forms), or
    None when the live list is unavailable — in which case callers fail open."""
    payload = await get_models_payload()
    if payload.get("_fallback"):
        return None
    ids: set[str] = set()
    for m in payload.get("models", []):
        mid = m.get("id")
        if mid:
            ids.add(mid)
            ids.add(mid.lstrip("~"))  # OpenRouter lists "…-latest" aliases as ~id
    return ids or None


async def assert_models_valid(member_models: list[str], chairman_model: str) -> None:
    """Reject councils that reference models OpenRouter can't serve, so an invalid
    chairman/member can't be saved and later 404 mid-run (which blanks Stage 3).
    Fails open if the live catalogue is unreachable."""
    valid = await valid_model_ids()
    if valid is None:
        return
    candidates = [m for m in (list(member_models) + [chairman_model]) if m]
    invalid = sorted({m for m in candidates if m.lstrip("~") not in valid})
    if invalid:
        raise HTTPException(
            status_code=400,
            detail="These models aren't available on OpenRouter: " + ", ".join(invalid),
        )


@router.get("/api/models/available")
async def list_available_models(current_user=Depends(get_current_user)):
    payload = await get_models_payload()
    return {"models": payload["models"]}


@router.get("/api/models/count")
async def public_models_count():
    """Public count of OpenRouter-callable models, for the marketing hero stat.
    Returns 0 when the live catalogue is unreachable so the frontend can fall
    back to its hardcoded "330+"."""
    payload = await get_models_payload()
    if payload.get("_fallback"):
        return {"count": 0}
    return {"count": len(payload.get("models", []))}


_FALLBACK_MODELS = [
    {"id": "openai/gpt-5.1", "name": "GPT-5.1", "context_length": 128000, "pricing": {}, "supports_images": True, "supports_reasoning": True},
    {"id": "anthropic/claude-sonnet-4.5", "name": "Claude Sonnet 4.5", "context_length": 200000, "pricing": {}, "supports_images": True, "supports_reasoning": True},
    {"id": "google/gemini-3.1-pro-preview", "name": "Gemini 3.1 Pro", "context_length": 1000000, "pricing": {}, "supports_images": True, "supports_reasoning": True},
    {"id": "x-ai/grok-4.3", "name": "Grok 4.3", "context_length": 131072, "pricing": {}, "supports_images": True, "supports_reasoning": True},
    {"id": "moonshotai/kimi-k2.5", "name": "Kimi K2.5", "context_length": 131072, "pricing": {}, "supports_images": False, "supports_reasoning": False},
    {"id": "qwen/qwen3.6-plus", "name": "Qwen 3.6 Plus", "context_length": 1000000, "pricing": {}, "supports_images": True, "supports_reasoning": True},
    {"id": "z-ai/glm-5.1", "name": "GLM-5.1", "context_length": 128000, "pricing": {}, "supports_images": False, "supports_reasoning": True},
    {"id": "qwen/qwen3.7-plus", "name": "Qwen 3.7 Plus", "context_length": 1000000, "pricing": {}, "supports_images": True, "supports_reasoning": True},
    {"id": "moonshotai/kimi-k2.7-code", "name": "Kimi K2.7 Code", "context_length": 131072, "pricing": {}, "supports_images": False, "supports_reasoning": False},
    {"id": "deepseek/deepseek-r1", "name": "DeepSeek R1", "context_length": 65536, "pricing": {}, "supports_images": False, "supports_reasoning": True},
    {"id": "perplexity/sonar-pro", "name": "Perplexity Sonar Pro", "context_length": 200000, "pricing": {}, "supports_images": False, "supports_reasoning": True},
]

"""Public benchmark scores + admin-only write endpoints.

Read is anonymous and cached at the edge (Vercel/Cloudfront) since the rows
change at most weekly. Write requires an `ADMIN_EMAILS` user.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_current_user, require_admin
from ..database import get_db
from ..models.benchmark import ModelBenchmark

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])


# ─── Schemas ────────────────────────────────────────────────────────────────

class BenchmarkRow(BaseModel):
    model_id: str
    display_name: str
    provider: str
    provider_logo_slug: Optional[str] = None
    context_window: Optional[int] = None
    input_cost_per_m_cents: Optional[int] = None
    output_cost_per_m_cents: Optional[int] = None
    intelligence_index: Optional[float] = None
    gpqa_diamond: Optional[float] = None
    math_500: Optional[float] = None
    livecodebench: Optional[float] = None
    mmlu_pro: Optional[float] = None
    aime_2025: Optional[float] = None
    source_urls: Optional[dict] = None
    last_updated: datetime
    is_published: bool = True


class BenchmarkUpsert(BaseModel):
    display_name: str
    provider: str
    provider_logo_slug: Optional[str] = None
    context_window: Optional[int] = None
    input_cost_per_m_cents: Optional[int] = Field(default=None, ge=0)
    output_cost_per_m_cents: Optional[int] = Field(default=None, ge=0)
    intelligence_index: Optional[float] = Field(default=None, ge=0, le=100)
    gpqa_diamond: Optional[float] = Field(default=None, ge=0, le=100)
    math_500: Optional[float] = Field(default=None, ge=0, le=100)
    livecodebench: Optional[float] = Field(default=None, ge=0, le=100)
    mmlu_pro: Optional[float] = Field(default=None, ge=0, le=100)
    aime_2025: Optional[float] = Field(default=None, ge=0, le=100)
    source_urls: Optional[dict] = None
    is_published: bool = True


# ─── Read (public, anonymous) ───────────────────────────────────────────────

@router.get("/models", response_model=list[BenchmarkRow])
async def list_benchmarks(db: AsyncSession = Depends(get_db)):
    """All published benchmark rows. No auth — feeds the public page."""
    result = await db.execute(
        select(ModelBenchmark)
        .where(ModelBenchmark.is_published.is_(True))
        .order_by(ModelBenchmark.intelligence_index.desc().nulls_last())
    )
    return list(result.scalars().all())


@router.get("/models/{model_id:path}", response_model=BenchmarkRow)
async def get_benchmark(model_id: str, db: AsyncSession = Depends(get_db)):
    row = await db.get(ModelBenchmark, model_id)
    if row is None or not row.is_published:
        raise HTTPException(status_code=404, detail="Not found")
    return row


# ─── Admin (write) ──────────────────────────────────────────────────────────

@router.post("/models/{model_id:path}", response_model=BenchmarkRow, status_code=status.HTTP_201_CREATED)
async def create_benchmark(
    model_id: str,
    payload: BenchmarkUpsert,
    _admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.get(ModelBenchmark, model_id)
    if existing is not None:
        raise HTTPException(status_code=409, detail="Row already exists; use PUT to update")
    row = ModelBenchmark(model_id=model_id, **payload.model_dump())
    db.add(row)
    await db.flush()
    return row


@router.put("/models/{model_id:path}", response_model=BenchmarkRow)
async def update_benchmark(
    model_id: str,
    payload: BenchmarkUpsert,
    _admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    row = await db.get(ModelBenchmark, model_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    await db.flush()
    return row


@router.delete("/models/{model_id:path}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_benchmark(
    model_id: str,
    _admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    row = await db.get(ModelBenchmark, model_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Not found")
    await db.delete(row)


# ─── Convenience: am-I-admin (for the frontend pencil-toggle) ───────────────

@router.get("/me/is-admin")
async def me_is_admin(user = Depends(get_current_user)):
    from ..config import ADMIN_EMAILS
    return {"is_admin": user.email.lower() in ADMIN_EMAILS}

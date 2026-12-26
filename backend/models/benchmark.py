"""Benchmark scores for the public `/benchmarks` page.

One row per OpenRouter model identifier. Nullable suite columns let us
publish honestly: blanks mean "lab hasn't released a score or the third-party
benchmark hasn't run them" — never a fabricated number.
"""

from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base


class ModelBenchmark(Base):
    __tablename__ = "model_benchmarks"

    # Primary key: OpenRouter slug, e.g. "openai/gpt-5.1".
    model_id: Mapped[str] = mapped_column(String(128), primary_key=True)

    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider_logo_slug: Mapped[str | None] = mapped_column(String(64))

    # Capability / cost meta
    context_window: Mapped[int | None] = mapped_column(Integer)
    input_cost_per_m_cents: Mapped[int | None] = mapped_column(Integer)
    output_cost_per_m_cents: Mapped[int | None] = mapped_column(Integer)

    # Benchmark suites (all 0–100 scale unless noted). Nullable on purpose.
    intelligence_index: Mapped[float | None] = mapped_column(Float)  # Artificial Analysis composite
    gpqa_diamond: Mapped[float | None] = mapped_column(Float)        # PhD-level science Q&A
    math_500: Mapped[float | None] = mapped_column(Float)            # Competition math
    livecodebench: Mapped[float | None] = mapped_column(Float)       # Post-training-cutoff coding
    mmlu_pro: Mapped[float | None] = mapped_column(Float)            # Expert-domain reasoning
    aime_2025: Mapped[float | None] = mapped_column(Float)           # American Invitational Math Exam 2025

    # Per-suite citation URLs, e.g. {"gpqa_diamond": "https://...", ...}.
    # Used in the row-detail drawer; never returned without published context.
    source_urls: Mapped[dict | None] = mapped_column(JSONB)

    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

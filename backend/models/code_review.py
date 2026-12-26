"""Persistent code-review records.

A review has two phases:
1. Ingest — clone/upload + pack the repo. We store the packed dump, the file
   tree, and ingest stats. `status` is "ingested" and the stage columns are null.
2. Run — fan the packed dump through the council. The stage1/2/3 + metadata
   columns are filled and `status` becomes "reviewed".

Run lifecycle: `ingested → running → (reviewed | failed)`. The work runs as a
background task with its own DB session so the result persists even if the
request-side SSE client disconnects (Railway HTTP proxy ~5 min). Failures
record their reason in `error_message`.

The packed dump is stored at the HIGH char budget once at ingest; the run step
trims it down to the selected capability level, so re-running at a different
level never needs a re-clone.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, Text, JSON, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base


class CodeReview(Base):
    __tablename__ = "code_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    council_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("councils.id"), nullable=True)

    # Where the code came from.
    source: Mapped[str] = mapped_column(String(16), nullable=False)  # "url" | "zip"
    repo_ref: Mapped[str] = mapped_column(String(512), nullable=False)  # git URL or zip filename
    title: Mapped[str] = mapped_column(String(200), default="Code review")

    # Ingest output.
    tree: Mapped[str | None] = mapped_column(Text)
    packed_code: Mapped[str | None] = mapped_column(Text)
    file_count: Mapped[int] = mapped_column(Integer, default=0)
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    total_bytes: Mapped[int] = mapped_column(Integer, default=0)
    packed_chars: Mapped[int] = mapped_column(Integer, default=0)
    languages: Mapped[list | None] = mapped_column(JSON)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)

    # Run input + output.
    capability_level: Mapped[str | None] = mapped_column(String(16))  # low | medium | high
    focus: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="ingested")  # ingested | running | reviewed | failed
    error_message: Mapped[str | None] = mapped_column(Text)  # populated when status="failed"
    stage1: Mapped[dict | None] = mapped_column(JSON)
    stage2: Mapped[dict | None] = mapped_column(JSON)
    stage3: Mapped[dict | None] = mapped_column(JSON)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON)
    cost_cents: Mapped[int | None] = mapped_column(Integer)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User")

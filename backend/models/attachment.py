"""Persistent attachment metadata.

Bytes live in Cloudflare R2 under `r2_key`; the DB row tracks ownership,
provenance, and (for text/PDF) the cached extracted text so we don't re-parse
on every conversation replay or export.

Lifecycle:
- Created on upload via POST /api/attachments — `conversation_id` and
  `message_id` are nullable; they're populated when the attachment is sent
  with a message.
- Soft-delete via `deleted_at`. A separate sweep (or the bucket's lifecycle
  rule) removes the object from R2 once the row is past retention.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base


class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    conversation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("conversations.id"), nullable=True, index=True
    )
    message_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("messages.id"), nullable=True, index=True
    )

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    # "text" | "image" | "pdf" — drives downstream rendering and prompt-splicing.
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    r2_key: Mapped[str] = mapped_column(String(512), nullable=False)
    # Cached for text/PDF so we don't re-extract on every replay/export.
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # True iff `extracted_text` was capped by MAX_EXTRACTED_CHARS at ingest.
    text_truncated: Mapped[bool] = mapped_column(default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

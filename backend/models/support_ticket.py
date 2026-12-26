"""Support ticket — a single in-app chat conversation between a user and Alex.

A ticket holds the full transcript (user + Alex turns) plus the classifier's
latest read on category/priority. Tickets are created lazily on the first
message and updated in place from then on.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    # open | awaiting_human | triaged | resolved
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    # question | complaint | bug | feature
    category: Mapped[str] = mapped_column(String(20), nullable=False, default="question", index=True)
    # low | normal | high
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="normal")

    title: Mapped[str] = mapped_column(String(200), nullable=False, default="New support ticket")

    # transcript: [{role: 'user'|'assistant', content: str, attachments?: [...]}]
    transcript: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # last_classification: raw classifier JSON for audit
    last_classification: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

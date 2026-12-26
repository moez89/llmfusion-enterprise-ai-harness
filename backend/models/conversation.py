import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Text, JSON, ForeignKey, Integer, Boolean, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    council_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("councils.id"), nullable=True)
    # Optional organising folder; null = "loose"/unfiled. SET NULL on folder
    # delete so removing a folder never deletes the conversations inside it.
    folder_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("folders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), default="New Conversation")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="conversations")
    council = relationship("Council", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at", lazy="noload")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # 'user' or 'assistant'
    content: Mapped[str | None] = mapped_column(Text)  # user message text
    stage1: Mapped[dict | None] = mapped_column(JSON)
    stage2: Mapped[dict | None] = mapped_column(JSON)
    stage3: Mapped[dict | None] = mapped_column(JSON)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON)
    cost_cents: Mapped[int | None] = mapped_column(Integer)
    # Generation lifecycle: 'complete' for finished/legacy rows, 'generating'
    # while a background council run is in progress, 'failed' on error. Lets a
    # client that reconnects after closing the tab resume an in-flight answer.
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="complete")
    error: Mapped[str | None] = mapped_column(Text)
    # Option C — Chairman-as-Advisor flow.
    # turn_type distinguishes:
    #   'council_run'    — full Stage 1/2/3 fan-out (the existing flow; legacy
    #                      rows are this by default)
    #   'clarification'  — chairman asked the user for more context before
    #                      forwarding to the council (turn-1 Clarifier persona)
    #   'chairman_only'  — chairman answered a follow-up alone, drawing on
    #                      prior council context (turn-2+ Advisor persona)
    # For clarification / chairman_only messages, `content` holds the assistant
    # text and stage1/2/3 are null.
    turn_type: Mapped[str] = mapped_column(String(32), nullable=False, default="council_run")
    # True when the chairman's structured output set suggests_council_rerun=true
    # on a chairman_only turn. The rewritten question + rationale live in
    # metadata_ alongside the rest of the chairman payload.
    escalation_suggested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # User's response to the rerun suggestion: True = approved + council fired,
    # False = declined, NULL = not asked / not yet answered.
    escalation_accepted: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")

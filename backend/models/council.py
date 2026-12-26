import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Text, JSON, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base


class Council(Base):
    __tablename__ = "councils"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    member_models: Mapped[list] = mapped_column(JSON, nullable=False)  # list of model IDs (1-12)
    chairman_model: Mapped[str] = mapped_column(String(255), nullable=False)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)
    template_slug: Mapped[str | None] = mapped_column(String(50), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="councils", foreign_keys=[user_id])
    conversations = relationship("Conversation", back_populates="council", lazy="noload")


class UserCouncilArchive(Base):
    """Per-user archive marker. Applies to both templates and user-created councils
    so the picker UX is uniform. A row here means: hide this council from this
    user's lists by default. Removing the row unarchives."""

    __tablename__ = "user_council_archives"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    council_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("councils.id", ondelete="CASCADE"), primary_key=True
    )
    archived_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

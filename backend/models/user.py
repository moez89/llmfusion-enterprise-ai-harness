import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    default_council_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("councils.id", ondelete="SET NULL"), nullable=True
    )
    # Referral program: this user's own shareable code, and who referred them.
    referral_code: Mapped[str | None] = mapped_column(String(16), unique=True, nullable=True, index=True)
    referred_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    # P2-17: stash the referral code at signup but defer attribution/reward
    # until the email is verified. Prevents credit farming via throwaway
    # signups that never pass the verification gate.
    pending_referral_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    mfa_secret_enc: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mfa_backup_codes_hash: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    conversations = relationship("Conversation", back_populates="user", lazy="noload")
    councils = relationship("Council", back_populates="user", lazy="noload", foreign_keys="Council.user_id")
    subscription = relationship("UserSubscription", back_populates="user", uselist=False, lazy="noload")
    credit_balance = relationship("CreditBalance", back_populates="user", uselist=False, lazy="noload")
    api_keys = relationship("ApiKey", back_populates="user", lazy="noload")
    oauth_accounts = relationship("OAuthAccount", back_populates="user", lazy="noload")

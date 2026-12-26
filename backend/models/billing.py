import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Integer, JSON, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from ..database import Base


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # payg, pro, scale
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    monthly_price_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # Legacy query-count cap. New plans use monthly_spend_cap_cents instead.
    monthly_query_limit: Mapped[int | None] = mapped_column(Integer)
    # Per-plan markup applied to raw OpenRouter cost. INTERNAL — never returned to clients.
    markup_basis_points: Mapped[int] = mapped_column(Integer, nullable=False, default=4000)
    # Fair-use cap in marked-up cents per billing period; NULL for PAYG.
    monthly_spend_cap_cents: Mapped[int | None] = mapped_column(Integer)
    # Credits granted on each paid monthly invoice; NULL for PAYG.
    # 1 credit = 1 cent of PAYG-rate usage.
    monthly_credit_grant_cents: Mapped[int | None] = mapped_column(Integer)
    # Minimum one-off top-up for PAYG users (cents). NULL for non-PAYG plans.
    min_topup_cents: Mapped[int | None] = mapped_column(Integer)
    stripe_price_id: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    subscriptions = relationship("UserSubscription", back_populates="plan", lazy="noload")


class UserSubscription(Base):
    __tablename__ = "user_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, nullable=False, index=True)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("plans.id"), nullable=False)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255))
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active")
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    queries_used_this_period: Mapped[int] = mapped_column(Integer, default=0)
    # Fair-use accumulator (marked-up cents). Reset at period rollover.
    spend_used_this_period_cents: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="subscription")
    plan = relationship("Plan", back_populates="subscriptions")


class CreditBalance(Base):
    __tablename__ = "credit_balances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), unique=True, nullable=False, index=True)
    balance_cents: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="credit_balance")
    transactions = relationship(
        "CreditTransaction",
        foreign_keys="[CreditTransaction.user_id]",
        primaryjoin="CreditBalance.user_id == CreditTransaction.user_id",
        back_populates="balance_owner",
        lazy="noload",
    )


class CreditTransaction(Base):
    __tablename__ = "credit_transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)  # positive = purchase, negative = usage
    description: Mapped[str | None] = mapped_column(String(255))
    stripe_payment_intent_id: Mapped[str | None] = mapped_column(String(255))
    # Stripe invoice that triggered a subscription credit grant — the dedupe
    # key that guarantees exactly one grant per paid invoice.
    stripe_invoice_id: Mapped[str | None] = mapped_column(String(255))
    conversation_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    balance_owner = relationship("CreditBalance", foreign_keys=[user_id],
                                  primaryjoin="CreditTransaction.user_id == CreditBalance.user_id",
                                  lazy="noload")


class QueryLog(Base):
    __tablename__ = "query_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(36))
    council_id: Mapped[str | None] = mapped_column(String(36))
    models_used: Mapped[list] = mapped_column(JSON, nullable=False)
    total_cost_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_cost_cents: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="web")  # 'web' or 'api'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

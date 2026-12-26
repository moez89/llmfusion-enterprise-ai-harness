"""Audit row for each product-update campaign dispatched via the admin UI.

One row is written every time an admin clicks "Send" on a Klaviyo draft. The
content of the campaign lives in Klaviyo — we only record who sent which
campaign when, for our own internal log.
"""

from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class ProductUpdateSend(Base):
    __tablename__ = "product_update_sends"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # Klaviyo campaign id (their primary key, opaque string).
    campaign_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # Snapshotted at send time so the audit row is meaningful even if the
    # campaign is later renamed/deleted in Klaviyo.
    campaign_name: Mapped[str | None] = mapped_column(String(255))
    sent_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=False, index=True
    )
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

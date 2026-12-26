"""Per-user GitHub App installation.

Maps an LLM Fusion user to the GitHub App installation they created so Code
Review can list and clone their selected (incl. private) repositories. We store
only the installation id and the account it's installed on — never a long-lived
token; short-lived installation tokens are minted on demand (see github_app).
One row per user (re-connecting updates it).
"""

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base


class GitHubConnection(Base):
    __tablename__ = "github_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, unique=True, index=True
    )
    installation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    # The GitHub account (user or org) the app is installed on.
    github_account: Mapped[str] = mapped_column(String(255), nullable=False)
    account_type: Mapped[str | None] = mapped_column(String(32))  # "User" | "Organization"

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

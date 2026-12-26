"""Support ticket data access."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm.attributes import flag_modified
from ..models.support_ticket import SupportTicket


class SupportTicketRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_id: str, title: str = "New support ticket") -> SupportTicket:
        ticket = SupportTicket(user_id=user_id, title=title, transcript=[])
        self.db.add(ticket)
        await self.db.flush()
        await self.db.refresh(ticket)
        return ticket

    async def get(self, ticket_id: str) -> SupportTicket | None:
        result = await self.db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id))
        return result.scalar_one_or_none()

    async def get_for_user(self, ticket_id: str, user_id: str) -> SupportTicket | None:
        result = await self.db.execute(
            select(SupportTicket).where(
                SupportTicket.id == ticket_id,
                SupportTicket.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: str) -> list[SupportTicket]:
        result = await self.db.execute(
            select(SupportTicket)
            .where(SupportTicket.user_id == user_id)
            .order_by(SupportTicket.updated_at.desc())
        )
        return list(result.scalars().all())

    async def list_all(self, status: str | None = None, category: str | None = None) -> list[SupportTicket]:
        stmt = select(SupportTicket).order_by(SupportTicket.updated_at.desc())
        if status:
            stmt = stmt.where(SupportTicket.status == status)
        if category:
            stmt = stmt.where(SupportTicket.category == category)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def counts_by_status(self, category: str | None = None) -> dict[str, int]:
        """Per-status ticket counts for the admin filter chips. Honours the
        active category filter so the chip totals match the visible list."""
        stmt = select(SupportTicket.status, func.count()).group_by(SupportTicket.status)
        if category:
            stmt = stmt.where(SupportTicket.category == category)
        result = await self.db.execute(stmt)
        counts = {status: int(n) for status, n in result.all()}
        # Always return every known status so chips render at 0 rather than vanish.
        return {s: counts.get(s, 0) for s in ("open", "awaiting_human", "triaged", "resolved")}

    async def append_message(self, ticket: SupportTicket, role: str, content: str, attachments: list | None = None) -> None:
        entry = {"role": role, "content": content}
        if attachments:
            entry["attachments"] = attachments
        ticket.transcript = (ticket.transcript or []) + [entry]
        flag_modified(ticket, "transcript")
        await self.db.flush()

    async def update_classification(
        self,
        ticket: SupportTicket,
        category: str,
        priority: str,
        title: str | None,
        raw: dict,
    ) -> None:
        ticket.category = category
        ticket.priority = priority
        if title:
            ticket.title = title[:200]
        ticket.last_classification = raw
        flag_modified(ticket, "last_classification")
        await self.db.flush()

    async def update_status(self, ticket: SupportTicket, status: str) -> None:
        ticket.status = status
        await self.db.flush()


def serialize(ticket: SupportTicket) -> dict:
    return {
        "id": ticket.id,
        "user_id": ticket.user_id,
        "status": ticket.status,
        "category": ticket.category,
        "priority": ticket.priority,
        "title": ticket.title,
        "transcript": ticket.transcript or [],
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
    }

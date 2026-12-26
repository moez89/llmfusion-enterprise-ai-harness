"""Conversation and message data access layer (replaces storage.py)."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from ..models.conversation import Conversation, Message
from ..models.council import Council
from ..models.attachment import Attachment


class ConversationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user_id: str, council_id: str | None = None) -> Conversation:
        conv = Conversation(user_id=user_id, council_id=council_id)
        self.db.add(conv)
        await self.db.flush()
        await self.db.refresh(conv)
        return conv

    async def get_by_id(self, conversation_id: str, user_id: str) -> Conversation | None:
        result = await self.db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(self, user_id: str) -> list[dict]:
        # Subquery for message count
        count_sub = (
            select(Message.conversation_id, func.count(Message.id).label("message_count"))
            .group_by(Message.conversation_id)
            .subquery()
        )
        stmt = (
            select(Conversation, count_sub.c.message_count, Council.name)
            .outerjoin(count_sub, Conversation.id == count_sub.c.conversation_id)
            .outerjoin(Council, Conversation.council_id == Council.id)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
        )
        result = await self.db.execute(stmt)
        rows = result.all()
        return [
            {
                "id": conv.id,
                "created_at": conv.created_at.isoformat(),
                "title": conv.title,
                "message_count": count or 0,
                "council_id": conv.council_id,
                "council_name": council_name,
                "folder_id": conv.folder_id,
            }
            for conv, count, council_name in rows
        ]

    async def update_title(self, conversation_id: str, title: str) -> None:
        result = await self.db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conv = result.scalar_one_or_none()
        if conv:
            conv.title = title
            await self.db.flush()

    async def set_folder(self, conversation_id: str, folder_id: str | None) -> None:
        result = await self.db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        conv = result.scalar_one_or_none()
        if conv:
            conv.folder_id = folder_id
            await self.db.flush()

    async def get_messages(self, conversation_id: str) -> list[Message]:
        result = await self.db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
        return list(result.scalars().all())

    async def add_user_message(self, conversation_id: str, content: str) -> Message:
        msg = Message(conversation_id=conversation_id, role="user", content=content)
        self.db.add(msg)
        await self.db.flush()
        return msg

    async def add_assistant_message(
        self,
        conversation_id: str,
        stage1: list,
        stage2: list,
        stage3: dict,
        metadata: dict | None = None,
        cost_cents: int | None = None,
        turn_type: str = "council_run",
    ) -> Message:
        msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            stage1=stage1,
            stage2=stage2,
            stage3=stage3,
            metadata_=metadata,
            cost_cents=cost_cents,
            turn_type=turn_type,
        )
        self.db.add(msg)
        await self.db.flush()
        return msg

    async def add_clarification_message(
        self,
        conversation_id: str,
        content: str,
        metadata: dict | None = None,
        cost_cents: int | None = None,
    ) -> Message:
        """Persist a chairman-clarification turn — assistant message asking
        the user for more context before the council fires. `content` is
        the rendered clarifying questions (the UI shows it as the chairman's
        message); `metadata` carries the structured ClarifyResult fields
        so the frontend can render the questions as a list rather than a
        single block of text."""
        msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            metadata_=metadata,
            cost_cents=cost_cents,
            turn_type="clarification",
        )
        self.db.add(msg)
        await self.db.flush()
        return msg

    async def add_chairman_only_message(
        self,
        conversation_id: str,
        content: str,
        metadata: dict | None = None,
        cost_cents: int | None = None,
        escalation_suggested: bool = False,
    ) -> Message:
        """Persist a chairman-only follow-up. `content` is the user-visible
        answer; `metadata` carries rewritten_question + rationale + the
        chairman model id. `escalation_suggested` flips the UI affordance
        for the rerun button on this message."""
        msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            metadata_=metadata,
            cost_cents=cost_cents,
            turn_type="chairman_only",
            escalation_suggested=escalation_suggested,
        )
        self.db.add(msg)
        await self.db.flush()
        return msg

    async def mark_escalation_accepted(
        self, message_id: str, accepted: bool,
    ) -> None:
        """Record the user's decision on a chairman-suggested rerun.
        Idempotent — calling twice doesn't change the second-write outcome."""
        msg = await self._get_message(message_id)
        if msg is None:
            return
        msg.escalation_accepted = accepted
        await self.db.flush()

    async def finalize_as_clarification(
        self,
        message_id: str,
        content: str,
        metadata: dict | None = None,
        cost_cents: int | None = None,
    ) -> None:
        """Convert a pending (status='generating') assistant row into a
        finished clarification turn. Used by the streaming endpoint, which
        creates the row up front so the client has a reconnect handle
        before the chairman flow is classified."""
        msg = await self._get_message(message_id)
        if msg is None:
            return
        msg.turn_type = "clarification"
        msg.content = content
        msg.metadata_ = metadata
        msg.status = "complete"
        if cost_cents is not None:
            msg.cost_cents = cost_cents
        await self.db.flush()

    async def finalize_as_chairman_only(
        self,
        message_id: str,
        content: str,
        metadata: dict | None = None,
        cost_cents: int | None = None,
        escalation_suggested: bool = False,
    ) -> None:
        """Convert a pending assistant row into a finished chairman_only turn.
        Streaming-endpoint counterpart of add_chairman_only_message."""
        msg = await self._get_message(message_id)
        if msg is None:
            return
        msg.turn_type = "chairman_only"
        msg.content = content
        msg.metadata_ = metadata
        msg.escalation_suggested = escalation_suggested
        msg.status = "complete"
        if cost_cents is not None:
            msg.cost_cents = cost_cents
        await self.db.flush()

    async def create_pending_assistant_message(self, conversation_id: str) -> Message:
        """Insert a placeholder assistant row in 'generating' status. Stages are
        filled in by the background council task as each one completes, so a
        client reconnecting after a tab close can read partial progress."""
        msg = Message(conversation_id=conversation_id, role="assistant", status="generating")
        self.db.add(msg)
        await self.db.flush()
        return msg

    async def _get_message(self, message_id: str) -> Message | None:
        result = await self.db.execute(select(Message).where(Message.id == message_id))
        return result.scalar_one_or_none()

    async def update_message_stage(
        self,
        message_id: str,
        stage_name: str,
        data,
        metadata: dict | None = None,
    ) -> None:
        """Checkpoint a single stage column (stage1/stage2/stage3) as it lands."""
        msg = await self._get_message(message_id)
        if msg is None:
            return
        setattr(msg, stage_name, data)
        if metadata is not None:
            msg.metadata_ = metadata
        await self.db.flush()

    async def complete_message(self, message_id: str, cost_cents: int | None = None) -> None:
        msg = await self._get_message(message_id)
        if msg is None:
            return
        msg.status = "complete"
        if cost_cents is not None:
            msg.cost_cents = cost_cents
        await self.db.flush()

    async def fail_message(self, message_id: str, error: str) -> None:
        msg = await self._get_message(message_id)
        if msg is None:
            return
        msg.status = "failed"
        msg.error = error[:2000] if error else error
        await self.db.flush()

    async def get_full_conversation(self, conversation_id: str, user_id: str) -> dict | None:
        conv = await self.get_by_id(conversation_id, user_id)
        if conv is None:
            return None
        messages = await self.get_messages(conversation_id)

        council_name = None
        member_count = None
        if conv.council_id:
            result = await self.db.execute(select(Council).where(Council.id == conv.council_id))
            council = result.scalar_one_or_none()
            if council:
                council_name = council.name
                member_count = len(council.member_models or [])

        # Load all attachments for this conversation in one query and group by message_id.
        att_result = await self.db.execute(
            select(Attachment)
            .where(
                Attachment.conversation_id == conversation_id,
                Attachment.deleted_at.is_(None),
            )
            .order_by(Attachment.created_at)
        )
        atts_by_message: dict[str, list[Attachment]] = {}
        for att in att_result.scalars().all():
            if att.message_id:
                atts_by_message.setdefault(att.message_id, []).append(att)

        return {
            "id": conv.id,
            "created_at": conv.created_at.isoformat(),
            "title": conv.title,
            "council_id": conv.council_id,
            "council_name": council_name,
            "member_count": member_count,
            "messages": [_serialize_message(m, atts_by_message.get(m.id, [])) for m in messages],
        }


def _serialize_attachment(att: Attachment) -> dict:
    return {
        "id": att.id,
        "filename": att.filename,
        "kind": att.kind,
        "mime_type": att.mime_type,
        "size_bytes": att.size_bytes,
    }


def _serialize_message(msg: Message, attachments: list[Attachment] | None = None) -> dict:
    serialized_atts = [_serialize_attachment(a) for a in (attachments or [])]
    if msg.role == "user":
        return {
            "role": "user",
            "content": msg.content,
            "attachments": serialized_atts,
        }
    return {
        "id": msg.id,
        "role": "assistant",
        # turn_type tells the UI which renderer to use: 'council_run' shows the
        # 3-stage view as before; 'clarification' renders content as the
        # chairman asking for more info; 'chairman_only' renders content as
        # the chairman's direct answer with the rerun-suggestion affordance.
        "turn_type": getattr(msg, "turn_type", "council_run"),
        # content carries the chairman's text for clarification and
        # chairman_only turns; null for legacy council_run rows.
        "content": msg.content,
        "stage1": msg.stage1,
        "stage2": msg.stage2,
        "stage3": msg.stage3,
        "metadata": msg.metadata_,
        "status": msg.status,
        "error": msg.error,
        # Escalation surface state — UI shows the rerun button when
        # escalation_suggested is true and escalation_accepted is null
        # (user hasn't responded yet); hides it after they decide.
        "escalation_suggested": getattr(msg, "escalation_suggested", False),
        "escalation_accepted": getattr(msg, "escalation_accepted", None),
        "attachments": serialized_atts,
    }

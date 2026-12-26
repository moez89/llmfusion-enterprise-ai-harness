"""MCP tool implementations — business logic run inside a user session."""

import json
from mcp import types
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from ..models.council import Council
from ..council import run_full_council, pop_stage_cost
from ..usage import authorize_query, record_usage
from ..config import COUNCIL_MODELS, CHAIRMAN_MODEL
from ..repositories.conversation_repo import ConversationRepository
from ..repositories.billing_repo import BillingRepository
from ..routers.councils import (
    assert_models_valid, get_models_payload,
    MAX_MEMBER_MODELS, MAX_COUNCILS_PER_USER,
)


async def _resolve_council(
    council_id: str | None, user, db: AsyncSession
) -> tuple[list[str], str, str | None, str]:
    """Returns (member_models, chairman_model, council_db_id, council_name).
    Resolution order: explicit council_id -> user.default_council_id -> global defaults.
    Chairman is always stripped from member_models defensively."""
    council = None
    if council_id:
        result = await db.execute(
            select(Council).where(
                or_(Council.id == council_id, Council.template_slug == council_id),
                or_(Council.user_id == user.id, Council.is_template == True),
            )
        )
        council = result.scalar_one_or_none()
    elif getattr(user, "default_council_id", None):
        result = await db.execute(select(Council).where(Council.id == user.default_council_id))
        council = result.scalar_one_or_none()

    if council:
        members = [m for m in council.member_models if m != council.chairman_model]
        return members, council.chairman_model, council.id, council.name

    members = [m for m in COUNCIL_MODELS if m != CHAIRMAN_MODEL]
    return members, CHAIRMAN_MODEL, None, "General Council"


# ─── Existing tools ──────────────────────────────────────────────────────────


async def list_councils_tool(user, db: AsyncSession) -> list[types.TextContent]:
    result = await db.execute(
        select(Council).where(
            or_(Council.user_id == user.id, Council.is_template == True)
        ).order_by(Council.is_template.desc(), Council.name)
    )
    councils = list(result.scalars().all())

    lines: list[str] = []
    user_councils = [c for c in councils if not c.is_template]
    templates = [c for c in councils if c.is_template]

    if user_councils:
        lines.append("## Your Councils")
        for c in user_councils:
            lines.append(f"- **{c.name}** (id: `{c.id}`)")
            lines.append(f"  Members ({len(c.member_models)}): {', '.join(c.member_models)}")
            lines.append(f"  Chairman: {c.chairman_model}")

    if templates:
        if lines:
            lines.append("")
        lines.append("## Template Councils")
        for c in templates:
            lines.append(f"- **{c.name}** (slug: `{c.template_slug}`)")
            lines.append(f"  Members ({len(c.member_models)}): {', '.join(c.member_models)}")
            lines.append(f"  Chairman: {c.chairman_model}")

    if not lines:
        lines.append("No councils available.")

    return [types.TextContent(type="text", text="\n".join(lines))]


async def query_council_tool(
    user, db: AsyncSession, question: str, council_id: str | None = None
) -> list[types.TextContent]:
    await authorize_query(db, user)

    member_models, chairman_model, council_db_id, council_name = await _resolve_council(
        council_id, user, db
    )

    stage1, stage2, stage3, metadata = await run_full_council(question, member_models, chairman_model)

    total_cost_usd = metadata.pop("total_cost_usd", 0.0)

    await record_usage(
        db, user, total_cost_usd,
        models_used=member_models + [chairman_model],
        council_id=council_db_id, source="api",
    )
    await db.commit()

    aggregate = metadata.get("aggregate_rankings", [])
    synthesis = stage3.get("response", "") if isinstance(stage3, dict) else str(stage3)

    lines = [
        f"## Council Answer",
        f"**Question:** {question}",
        f"**Council:** {council_name} — {len(member_models)} members + {chairman_model} (chairman)",
        "",
    ]

    if aggregate:
        lines.append("### Rankings (best to worst)")
        for entry in aggregate:
            lines.append(
                f"{entry['average_rank']:.1f}. {entry['model']} "
                f"(ranked by {entry['rankings_count']} peers)"
            )
        lines.append("")

    lines.extend(["### Final Synthesis", synthesis])

    return [types.TextContent(type="text", text="\n".join(lines))]


async def get_query_detail_tool(user, db: AsyncSession, query_id: str) -> list[types.TextContent]:
    from ..models.billing import QueryLog

    result = await db.execute(
        select(QueryLog).where(QueryLog.id == query_id, QueryLog.user_id == user.id)
    )
    log = result.scalar_one_or_none()

    if not log:
        return [types.TextContent(type="text", text="Query not found or access denied.")]

    data = {
        "id": log.id,
        "created_at": log.created_at.isoformat() if log.created_at else None,
        "source": log.source,
        "models_used": log.models_used,
        "conversation_id": log.conversation_id,
        "council_id": log.council_id,
    }
    return [types.TextContent(type="text", text=json.dumps(data, indent=2))]


# ─── New tools ────────────────────────────────────────────────────────────────


async def create_council_tool(
    user, db: AsyncSession,
    name: str, member_models: list[str], chairman_model: str,
    description: str | None = None,
) -> list[types.TextContent]:
    count_result = await db.execute(
        select(Council).where(Council.user_id == user.id)
    )
    if len(count_result.scalars().all()) >= MAX_COUNCILS_PER_USER:
        return [types.TextContent(type="text", text=f"Error: Maximum {MAX_COUNCILS_PER_USER} custom councils allowed.")]

    if not member_models:
        return [types.TextContent(type="text", text="Error: At least one council member is required.")]
    if len(member_models) > MAX_MEMBER_MODELS:
        return [types.TextContent(type="text", text=f"Error: Maximum {MAX_MEMBER_MODELS} council members allowed.")]
    if chairman_model in member_models:
        return [types.TextContent(type="text", text="Error: Chairman cannot also be a council member.")]

    try:
        await assert_models_valid(member_models, chairman_model)
    except Exception as e:
        return [types.TextContent(type="text", text=f"Error: {e}")]

    council = Council(
        user_id=user.id,
        name=name.strip(),
        description=description,
        member_models=member_models,
        chairman_model=chairman_model,
        is_template=False,
    )
    db.add(council)
    await db.flush()
    await db.refresh(council)
    await db.commit()

    lines = [
        f"Council **{council.name}** created successfully.",
        f"- ID: `{council.id}`",
        f"- Members ({len(council.member_models)}): {', '.join(council.member_models)}",
        f"- Chairman: {council.chairman_model}",
    ]
    return [types.TextContent(type="text", text="\n".join(lines))]


async def update_council_tool(
    user, db: AsyncSession,
    council_id: str,
    name: str | None = None,
    member_models: list[str] | None = None,
    chairman_model: str | None = None,
    description: str | None = None,
) -> list[types.TextContent]:
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        return [types.TextContent(type="text", text="Error: Council not found.")]
    if not council.is_template and council.user_id != user.id:
        return [types.TextContent(type="text", text="Error: Cannot edit this council.")]

    if name is not None:
        council.name = name.strip()
    if description is not None:
        council.description = description
    if member_models is not None:
        if len(member_models) > MAX_MEMBER_MODELS:
            return [types.TextContent(type="text", text=f"Error: Maximum {MAX_MEMBER_MODELS} members.")]
        council.member_models = member_models
    if chairman_model is not None:
        council.chairman_model = chairman_model

    if council.chairman_model in council.member_models:
        return [types.TextContent(type="text", text="Error: Chairman cannot also be a council member.")]

    try:
        await assert_models_valid(council.member_models, council.chairman_model)
    except Exception as e:
        return [types.TextContent(type="text", text=f"Error: {e}")]

    await db.flush()
    await db.commit()

    lines = [
        f"Council **{council.name}** updated.",
        f"- Members ({len(council.member_models)}): {', '.join(council.member_models)}",
        f"- Chairman: {council.chairman_model}",
    ]
    return [types.TextContent(type="text", text="\n".join(lines))]


async def delete_council_tool(user, db: AsyncSession, council_id: str) -> list[types.TextContent]:
    result = await db.execute(select(Council).where(Council.id == council_id))
    council = result.scalar_one_or_none()
    if not council:
        return [types.TextContent(type="text", text="Error: Council not found.")]
    if not council.is_template and council.user_id != user.id:
        return [types.TextContent(type="text", text="Error: Cannot delete this council.")]

    available = await db.execute(
        select(Council).where(or_(Council.user_id == user.id, Council.is_template == True))
    )
    if len(available.scalars().all()) <= 1:
        return [types.TextContent(type="text", text="Error: You must keep at least one council.")]

    if getattr(user, "default_council_id", None) == council.id:
        user.default_council_id = None
        db.add(user)

    name = council.name
    await db.delete(council)
    await db.commit()

    return [types.TextContent(type="text", text=f"Council **{name}** deleted.")]


async def list_models_tool(user, db: AsyncSession) -> list[types.TextContent]:
    payload = await get_models_payload()
    models = payload.get("models", [])

    lines = [f"## Available Models ({len(models)} total)", ""]
    for m in models[:100]:
        ctx = m.get("context_length")
        ctx_str = f" · {ctx:,} ctx" if ctx else ""
        img = " · images" if m.get("supports_images") else ""
        lines.append(f"- `{m['id']}` — {m['name']}{ctx_str}{img}")

    if len(models) > 100:
        lines.append(f"\n... and {len(models) - 100} more.")

    return [types.TextContent(type="text", text="\n".join(lines))]


async def list_conversations_tool(user, db: AsyncSession) -> list[types.TextContent]:
    repo = ConversationRepository(db)
    convs = await repo.list_for_user(user.id)

    if not convs:
        return [types.TextContent(type="text", text="No conversations found.")]

    lines = [f"## Your Conversations ({len(convs)} total)", ""]
    for c in convs[:50]:
        title = c.get("title") or "Untitled"
        msgs = c.get("message_count", 0)
        council = c.get("council_name") or "Default"
        lines.append(f"- **{title}** (id: `{c['id']}`) — {msgs} messages · {council}")

    if len(convs) > 50:
        lines.append(f"\n... and {len(convs) - 50} more.")

    return [types.TextContent(type="text", text="\n".join(lines))]


async def get_conversation_tool(user, db: AsyncSession, conversation_id: str) -> list[types.TextContent]:
    repo = ConversationRepository(db)
    conv = await repo.get_full_conversation(conversation_id, user.id)

    if not conv:
        return [types.TextContent(type="text", text="Conversation not found or access denied.")]

    lines = [
        f"## {conv.get('title') or 'Untitled conversation'}",
        f"ID: `{conv['id']}` · Created: {conv.get('created_at', 'N/A')}",
    ]
    if conv.get("council_name"):
        lines.append(f"Council: {conv['council_name']}")
    lines.append("")

    for msg in conv.get("messages", []):
        if msg.get("role") == "user":
            lines.append(f"**You:** {msg.get('content', '')}")
            lines.append("")
        else:
            stage3 = msg.get("stage3") or {}
            synthesis = stage3.get("response", "") if isinstance(stage3, dict) else str(stage3)
            lines.append(f"**Council:** {synthesis[:500]}")
            if len(synthesis) > 500:
                lines.append("*(truncated — use the web UI or API export for the full response)*")
            lines.append("")

    return [types.TextContent(type="text", text="\n".join(lines))]


async def check_credits_tool(user, db: AsyncSession) -> list[types.TextContent]:
    repo = BillingRepository(db)
    balance = await repo.get_or_create_balance(user.id)
    dollars = balance.balance_cents / 100
    return [types.TextContent(type="text", text=f"Your current credit balance: **${dollars:.2f}** ({balance.balance_cents} cents).")]


async def get_usage_tool(user, db: AsyncSession) -> list[types.TextContent]:
    repo = BillingRepository(db)
    logs = await repo.list_query_logs(user.id, limit=20)
    txns = await repo.list_transactions(user.id, limit=20)

    lines = ["## Recent Usage", ""]

    if logs:
        lines.append("### Queries (last 20)")
        for log in logs:
            date = log.created_at.strftime("%Y-%m-%d %H:%M") if log.created_at else "N/A"
            cost = f"${log.total_cost_cents / 100:.2f}" if log.total_cost_cents else "$0.00"
            models_count = len(log.models_used) if log.models_used else 0
            lines.append(f"- {date} · {cost} · {models_count} models · {log.source}")
    else:
        lines.append("No queries yet.")

    lines.append("")

    if txns:
        lines.append("### Transactions (last 20)")
        for txn in txns:
            date = txn.created_at.strftime("%Y-%m-%d %H:%M") if txn.created_at else "N/A"
            sign = "+" if txn.amount_cents >= 0 else ""
            lines.append(f"- {date} · {sign}${txn.amount_cents / 100:.2f} · {txn.description}")
    else:
        lines.append("No transactions yet.")

    return [types.TextContent(type="text", text="\n".join(lines))]

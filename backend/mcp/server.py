"""MCP server — SSE transport mounted at /mcp/ on the main FastAPI app.

Each SSE connection gets its own Server instance with the authenticated user
captured in closure — no global state or session-ID lookups needed.

Client configuration:
  SSE URL:  https://<domain>/mcp/sse
  Auth:     Authorization: Bearer lc_<your-api-key>

Tools exposed:
  query_council(question, council_id?)  — run a council query
  list_councils()                       — list available councils
  get_query_detail(query_id)            — retrieve a past query log entry
  create_council(name, member_models, chairman_model, description?)
  update_council(council_id, name?, member_models?, chairman_model?, description?)
  delete_council(council_id)            — delete a council
  list_models()                         — list available LLM models
  list_conversations()                  — list recent conversations
  get_conversation(conversation_id)     — get conversation detail
  check_credits()                       — check credit balance
  get_usage()                           — get recent usage and transactions
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp import types

from ..database import get_db, AsyncSessionLocal
from ..auth import get_current_user
from .tools import (
    list_councils_tool, query_council_tool, get_query_detail_tool,
    create_council_tool, update_council_tool, delete_council_tool,
    list_models_tool, list_conversations_tool, get_conversation_tool,
    check_credits_tool, get_usage_tool,
)

router = APIRouter(prefix="/mcp", tags=["mcp"])

# A single shared SSE transport routes messages to the right session internally.
sse_transport = SseServerTransport("/mcp/messages")


def _build_server(user, db: AsyncSession) -> Server:
    """Return a fresh Server instance with user context captured in closures."""
    server = Server("llm-fusion")

    @server.list_tools()
    async def _list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name="query_council",
                description=(
                    "Run a question through the LLM Fusion deliberation system. "
                    "Returns ranked individual responses and a chairman-synthesized final answer."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "question": {
                            "type": "string",
                            "description": "The question or prompt to send to the council.",
                        },
                        "council_id": {
                            "type": "string",
                            "description": (
                                "Optional council ID (UUID) or template slug "
                                "(e.g. 'reasoning', 'coders', 'general'). "
                                "Defaults to the General Council."
                            ),
                        },
                    },
                    "required": ["question"],
                },
            ),
            types.Tool(
                name="list_councils",
                description="List all councils available to you, including pre-made templates.",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="get_query_detail",
                description="Retrieve metadata for a past query log entry by its ID.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query_id": {
                            "type": "string",
                            "description": "The UUID of the query log entry.",
                        },
                    },
                    "required": ["query_id"],
                },
            ),
            types.Tool(
                name="create_council",
                description=(
                    "Create a new custom council with your chosen models. "
                    "The chairman synthesizes the final answer and must not be in the member list."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name for the council (e.g. 'My Research Team').",
                        },
                        "member_models": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of OpenRouter model IDs for council members (1-12).",
                        },
                        "chairman_model": {
                            "type": "string",
                            "description": "OpenRouter model ID for the chairman (must not be in member list).",
                        },
                        "description": {
                            "type": "string",
                            "description": "Optional description of the council's purpose.",
                        },
                    },
                    "required": ["name", "member_models", "chairman_model"],
                },
            ),
            types.Tool(
                name="update_council",
                description="Update an existing custom council's name, models, or description.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "council_id": {
                            "type": "string",
                            "description": "UUID of the council to update.",
                        },
                        "name": {
                            "type": "string",
                            "description": "New name for the council.",
                        },
                        "member_models": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "New list of member model IDs (1-12).",
                        },
                        "chairman_model": {
                            "type": "string",
                            "description": "New chairman model ID.",
                        },
                        "description": {
                            "type": "string",
                            "description": "New description.",
                        },
                    },
                    "required": ["council_id"],
                },
            ),
            types.Tool(
                name="delete_council",
                description="Delete a custom council. You must keep at least one council.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "council_id": {
                            "type": "string",
                            "description": "UUID of the council to delete.",
                        },
                    },
                    "required": ["council_id"],
                },
            ),
            types.Tool(
                name="list_models",
                description="List all available LLM models from the OpenRouter catalogue, including context window sizes and image support.",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="list_conversations",
                description="List your recent conversations with titles, message counts, and council names.",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="get_conversation",
                description="Get the full content of a conversation including all messages and council responses.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "conversation_id": {
                            "type": "string",
                            "description": "UUID of the conversation to retrieve.",
                        },
                    },
                    "required": ["conversation_id"],
                },
            ),
            types.Tool(
                name="check_credits",
                description="Check your current credit balance.",
                inputSchema={"type": "object", "properties": {}},
            ),
            types.Tool(
                name="get_usage",
                description="Get your recent query history and credit transactions.",
                inputSchema={"type": "object", "properties": {}},
            ),
        ]

    @server.call_tool()
    async def _call_tool(
        name: str, arguments: dict | None
    ) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
        args = arguments or {}
        # Each tool call gets its own DB session so long-running queries don't
        # leave the SSE connection's session in a dirty state.
        async with AsyncSessionLocal() as tool_db:
            try:
                if name == "query_council":
                    if "question" not in args:
                        return [types.TextContent(type="text", text="Error: 'question' is required.")]
                    return await query_council_tool(
                        user=user, db=tool_db,
                        question=args["question"],
                        council_id=args.get("council_id"),
                    )
                elif name == "list_councils":
                    return await list_councils_tool(user=user, db=tool_db)
                elif name == "get_query_detail":
                    if "query_id" not in args:
                        return [types.TextContent(type="text", text="Error: 'query_id' is required.")]
                    return await get_query_detail_tool(user=user, db=tool_db, query_id=args["query_id"])
                elif name == "create_council":
                    for field in ("name", "member_models", "chairman_model"):
                        if field not in args:
                            return [types.TextContent(type="text", text=f"Error: '{field}' is required.")]
                    return await create_council_tool(
                        user=user, db=tool_db,
                        name=args["name"],
                        member_models=args["member_models"],
                        chairman_model=args["chairman_model"],
                        description=args.get("description"),
                    )
                elif name == "update_council":
                    if "council_id" not in args:
                        return [types.TextContent(type="text", text="Error: 'council_id' is required.")]
                    return await update_council_tool(
                        user=user, db=tool_db,
                        council_id=args["council_id"],
                        name=args.get("name"),
                        member_models=args.get("member_models"),
                        chairman_model=args.get("chairman_model"),
                        description=args.get("description"),
                    )
                elif name == "delete_council":
                    if "council_id" not in args:
                        return [types.TextContent(type="text", text="Error: 'council_id' is required.")]
                    return await delete_council_tool(user=user, db=tool_db, council_id=args["council_id"])
                elif name == "list_models":
                    return await list_models_tool(user=user, db=tool_db)
                elif name == "list_conversations":
                    return await list_conversations_tool(user=user, db=tool_db)
                elif name == "get_conversation":
                    if "conversation_id" not in args:
                        return [types.TextContent(type="text", text="Error: 'conversation_id' is required.")]
                    return await get_conversation_tool(user=user, db=tool_db, conversation_id=args["conversation_id"])
                elif name == "check_credits":
                    return await check_credits_tool(user=user, db=tool_db)
                elif name == "get_usage":
                    return await get_usage_tool(user=user, db=tool_db)
                else:
                    return [types.TextContent(type="text", text=f"Unknown tool: {name}")]
            except HTTPException as exc:
                return [types.TextContent(type="text", text=f"Error {exc.status_code}: {exc.detail}")]
            except Exception as exc:
                return [types.TextContent(type="text", text=f"Error: {exc}")]

    return server


@router.get("/sse")
async def mcp_sse(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """SSE endpoint — clients connect here to start an MCP session.

    Pass your API key as:  Authorization: Bearer lc_<key>
    """
    # Validate auth before opening the SSE stream.
    user = await get_current_user(request, db=db)

    session_server = _build_server(user, db)

    async with sse_transport.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await session_server.run(
            streams[0],
            streams[1],
            session_server.create_initialization_options(),
        )


@router.post("/messages")
async def mcp_messages(request: Request):
    """Message endpoint — the SSE transport instructs clients to POST here."""
    await sse_transport.handle_post_message(
        request.scope, request.receive, request._send
    )

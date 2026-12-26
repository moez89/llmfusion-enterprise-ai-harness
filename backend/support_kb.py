"""Static knowledge base for the in-app support assistant (Alex).

The bot's system prompt embeds the INDEX (id + title + summary) so it stays
cheap. When Alex references a guide it emits `[[guide:<id>]]` and the
frontend renders the screenshot + steps inline.
"""

GUIDES: dict[str, dict] = {
    "create-council": {
        "title": "Create a council",
        "summary": "Pick the models that will deliberate on your questions.",
        "steps": [
            "Open the sidebar and click 'New council'.",
            "Give it a name (e.g. 'Reasoning trio') and pick 3–7 models.",
            "Choose one model as Chairman — it synthesises the final answer.",
            "Save. The council is now available in the chat selector.",
        ],
        # Static file under /static/support/<id>.png if available — optional.
        "screenshot": "create-council.png",
    },
    "default-council": {
        "title": "Set your default council",
        "summary": "Choose which council loads when you open a fresh chat.",
        "steps": [
            "Go to 'My Councils' from the sidebar.",
            "Click the star icon on the council you want as default.",
            "New chats will use that council unless you switch in the chat header.",
        ],
        "screenshot": "default-council.png",
    },
    "billing-credits": {
        "title": "Top up credits",
        "summary": "Pay-as-you-go: prepaid credits from a $5 minimum top-up, and they never expire.",
        "steps": [
            "Open 'Usage & Billing' from the sidebar.",
            "Pick a suggested amount or enter your own ($5 minimum).",
            "Checkout runs through Stripe. Receipts arrive by email.",
            "Credits never expire — they stay on your balance until you use them.",
        ],
        "screenshot": "billing-credits.png",
    },
    "referrals": {
        "title": "Earn referral credits",
        "summary": "Share your link — both you and your friend get $5 credit.",
        "steps": [
            "Open 'Free $5 credit' from the sidebar.",
            "Copy your personal referral link.",
            "When a friend signs up through it, you both get $5 in credits.",
        ],
        "screenshot": "referrals.png",
    },
    "api-keys": {
        "title": "Get an API key",
        "summary": "Use LLM Fusion from your own code or via the MCP server.",
        "steps": [
            "Open 'Settings' from the sidebar.",
            "Under 'API Keys', click 'Create key' and copy the value once.",
            "Send it as a Bearer token: Authorization: Bearer lc_YOUR_KEY.",
            "See llmfusion.app/developers for the full API & MCP reference.",
        ],
        "screenshot": "api-keys.png",
    },
    "api-docs": {
        "title": "API & MCP documentation",
        "summary": "Full REST API reference and MCP integration guide for developers.",
        "steps": [
            "Visit llmfusion.app/developers for the complete API reference.",
            "Create an API key in Settings to authenticate requests.",
            "Use Bearer token auth: Authorization: Bearer lc_YOUR_KEY.",
            "The REST API is at /api/v1/ — query councils, manage conversations, check credits.",
            "The MCP server is at /mcp/sse for AI agent integration (Claude, Cursor, etc.).",
        ],
        "screenshot": "api-docs.png",
    },
    "how-it-works": {
        "title": "How LLM Fusion works",
        "summary": "Three-stage deliberation: parallel answers, anonymous peer review, synthesis.",
        "steps": [
            "Stage 1 — every council model answers your question in parallel.",
            "Stage 2 — each model evaluates the *anonymised* set and ranks them.",
            "Stage 3 — the Chairman synthesises a single final answer.",
            "All raw outputs are inspectable in the UI — nothing is hidden.",
        ],
        "screenshot": "how-it-works.png",
    },
}


def render_index_for_prompt() -> str:
    """Build the small index that goes inside Alex's system prompt."""
    lines = ["# LLM Fusion knowledge base", ""]
    for gid, guide in GUIDES.items():
        lines.append(f"- [[guide:{gid}]] **{guide['title']}** — {guide['summary']}")
    return "\n".join(lines)


def get_guide(guide_id: str) -> dict | None:
    return GUIDES.get(guide_id)


def list_guides() -> list[dict]:
    return [{"id": gid, **g} for gid, g in GUIDES.items()]

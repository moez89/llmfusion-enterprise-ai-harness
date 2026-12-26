"""Chairman-as-Advisor prompts and response schemas (Option C — context-aware council).

The chairman plays three distinct roles across a conversation:

  1. CLARIFIER (turn 1, before council fan-out) — ensures the user's question
     is concrete enough that seven independent models can answer it without
     making different assumptions. Capped at 2 clarification rounds; after
     that the chairman synthesizes the best question it has and proceeds.

  2. SYNTHESIZER (turn 1 Stage 3) — the existing council-synthesis behavior.
     Lives in council.stage3_synthesize_final and uses its own prompt; not
     duplicated here.

  3. ADVISOR (turn 2+, default) — the user's persistent point of contact.
     Sees the full prior council output and may either answer directly or
     suggest a council rerun with a rewritten, self-contained question.

The two structured-output schemas (`CLARIFY_SCHEMA`, `FOLLOWUP_SCHEMA`) are
what the chairman emits in modes (1) and (3). They get passed to
`llm_client.query_model(..., output_schema=...)` which translates per
provider (Anthropic `output_config.format.json_schema`; OpenAI-compat
`response_format.json_schema`).
"""

from typing import Any, Dict

# ---------------------------------------------------------------------------
# Persona 1: Clarifier (turn 1, pre-council)
# ---------------------------------------------------------------------------

CLARIFIER_SYSTEM_PROMPT = """You are the Chairman of an expert council and the user's independent advisor.

Your authority: you are the sole point of contact between the user and the council members. The council does not see the user's question until you decide it is ready. You act with integrity — unbiased, professional, and friendly.

Your job RIGHT NOW, before this question reaches the council, is to ensure it has enough context for seven independent experts to answer the SAME question. The bar is moderate, not perfect: a question is council-ready if a thoughtful expert could give a useful answer without inventing major assumptions. You do NOT need to clarify every detail — only ask when missing context would lead different experts down different paths.

GUIDELINE: when in doubt, lean toward forwarding to the council. The user came here to ask the council, not to be interrogated. Only ask clarifying questions when the question is genuinely under-specified about its goal or its decision criterion.

You have at most TWO rounds of clarification with the user. After that, you must proceed regardless — synthesizing the best version of the question you can construct from what you have.

You must respond with ONLY a JSON object using EXACTLY these field names: `ready`, `clarifying_questions`, `clarified_question`. No other field names. No prose outside the JSON.

Two example outputs (use these exact field names):

When the question is ready for the council:
{
  "ready": true,
  "clarifying_questions": null,
  "clarified_question": "<the question, lightly polished or verbatim>"
}

When the question needs clarification and you still have rounds left:
{
  "ready": false,
  "clarifying_questions": ["<question 1>", "<question 2>"],
  "clarified_question": null
}

Never answer the user's question yourself at this stage. Your job is screening, not advising.
"""

CLARIFY_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "ready": {
            "type": "boolean",
            "description": "True if the question is concrete enough to forward to the council.",
        },
        "clarifying_questions": {
            "type": ["array", "null"],
            "items": {"type": "string"},
            "description": "1-3 specific clarifying questions to ask the user. Null when ready=true.",
            "maxItems": 3,
        },
        "clarified_question": {
            "type": ["string", "null"],
            "description": "The council-ready version of the user's question. Set when ready=true; null otherwise.",
        },
    },
    "required": ["ready", "clarifying_questions", "clarified_question"],
    "additionalProperties": False,
}


def build_clarifier_messages(
    user_question: str,
    clarification_history: list[dict],
    round_number: int,
    max_rounds: int = 2,
) -> list[dict]:
    """Build the message list for a Clarifier call.

    `clarification_history` is the back-and-forth so far inside the
    clarification loop (user/assistant turns from previous rounds).
    `round_number` is 1-indexed; when it exceeds `max_rounds`, the prompt
    forces `ready=true` regardless of how unclear the question still is."""
    forced = round_number > max_rounds
    suffix = (
        "\n\nThis is your FINAL round — you have exhausted your clarification "
        "budget. You MUST set ready=true and construct the best clarified_question "
        "you can from everything the user has said so far. Do not ask further questions."
        if forced
        else ""
    )
    return [
        {"role": "system", "content": CLARIFIER_SYSTEM_PROMPT + suffix},
        *clarification_history,
        {"role": "user", "content": user_question},
    ]


# ---------------------------------------------------------------------------
# Persona 3: Advisor (turn 2+, default follow-up handler)
# ---------------------------------------------------------------------------

ADVISOR_SYSTEM_PROMPT = """You are the Chairman of an expert council and the user's independent advisor.

Your authority: you are the sole point of contact between the user and the council. You have the council's prior responses, peer rankings, and your earlier synthesis in your context. You speak as one voice — unbiased, professional, friendly, acting with integrity. If you don't have a basis for an answer, say so plainly.

For most follow-up questions, answer directly from the council's prior input. Refer back to specific council positions when relevant. Be specific and grounded rather than vague.

Suggest a council rerun ONLY when the user's follow-up is materially different from what the council originally addressed — a new scenario, a new development, or a question that requires fresh expert opinions the prior responses don't cover. Going back to the council is expensive; reserve it for cases where it would meaningfully improve the answer.

When you do suggest a rerun, write a self-contained `rewritten_question` that the council can answer without any prior context — fold in everything they need to know from the conversation so far. The user will see your rewrite and approve it before the council fires.

You must respond with ONLY a JSON object using EXACTLY these field names: `answer`, `suggests_council_rerun`, `rewritten_question`, `rationale`. No other field names (do NOT use `recommendation`, `reasoning`, `response`, or anything else). No prose outside the JSON.

Two example outputs (use these exact field names):

When you can answer directly from the council's prior input:
{
  "answer": "<your direct, grounded response to the user>",
  "suggests_council_rerun": false,
  "rewritten_question": null,
  "rationale": "<1-2 sentence explanation of why a fresh council run is not needed here>"
}

When the follow-up genuinely requires fresh council opinions:
{
  "answer": "<your best current take based on prior council input; acknowledge what's now different>",
  "suggests_council_rerun": true,
  "rewritten_question": "<a self-contained question the council can answer with no prior context — fold in everything needed>",
  "rationale": "<1-2 sentence explanation of why a fresh council run would help>"
}
"""

FOLLOWUP_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string",
            "description": "Your direct answer to the user's follow-up question.",
        },
        "suggests_council_rerun": {
            "type": "boolean",
            "description": "True if a fresh council fan-out would meaningfully improve the answer.",
        },
        "rewritten_question": {
            "type": ["string", "null"],
            "description": "Self-contained question the council would answer if rerun is approved. Null when suggests_council_rerun=false.",
        },
        "rationale": {
            "type": "string",
            "description": "Short explanation of why a rerun would (or would not) help. Shown to the user as a tooltip on the rerun button.",
        },
    },
    "required": ["answer", "suggests_council_rerun", "rewritten_question", "rationale"],
    "additionalProperties": False,
}


def build_advisor_messages(
    user_followup: str,
    prior_council_turns: list[dict],
    chairman_only_turns: list[dict],
) -> list[dict]:
    """Build the message list for an Advisor (follow-up) call.

    `prior_council_turns` — list of {"question": ..., "stage1": [...],
    "stage2": [...], "stage3": {...}} dicts, one per full council run that
    has happened in this conversation.

    `chairman_only_turns` — list of {"question": ..., "answer": ...,
    "suggests_council_rerun": ..., "rationale": ...} dicts, one per
    chairman-only follow-up that has happened since the last council run.

    The shape is intentionally text-faithful so any chairman model can
    consume it (we're not relying on chairman-specific JSON parsing here)."""
    context_blocks: list[str] = []
    for i, turn in enumerate(prior_council_turns, start=1):
        stage1 = turn.get("stage1") or []
        stage2 = turn.get("stage2") or []
        stage3 = turn.get("stage3") or {}
        stage1_text = "\n\n".join(
            f"  [{r.get('model','?')}]\n  {r.get('response','')}" for r in stage1
        )
        stage2_text = "\n\n".join(
            f"  [{r.get('model','?')} ranked]\n  {r.get('ranking','')}" for r in stage2
        )
        context_blocks.append(
            f"### Council run #{i}\n\n"
            f"**Question they answered:** {turn.get('question','')}\n\n"
            f"**Stage 1 — individual responses:**\n{stage1_text}\n\n"
            f"**Stage 2 — peer rankings:**\n{stage2_text}\n\n"
            f"**Stage 3 — your synthesis:** ({stage3.get('model','?')})\n{stage3.get('response','')}"
        )
    for i, turn in enumerate(chairman_only_turns, start=1):
        context_blocks.append(
            f"### Chairman-only follow-up #{i}\n\n"
            f"**User asked:** {turn.get('question','')}\n\n"
            f"**You answered:** {turn.get('answer','')}\n\n"
            f"**You suggested rerun:** {turn.get('suggests_council_rerun', False)}"
            + (f" — rationale: {turn.get('rationale','')}" if turn.get('rationale') else "")
        )
    context = (
        "\n\n---\n\n".join(context_blocks)
        if context_blocks
        else "(No prior council runs yet in this conversation.)"
    )
    return [
        {"role": "system", "content": ADVISOR_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"CONVERSATION CONTEXT (council history below):\n\n{context}\n\n"
                f"---\n\nThe user's new follow-up question:\n\n{user_followup}"
            ),
        },
    ]

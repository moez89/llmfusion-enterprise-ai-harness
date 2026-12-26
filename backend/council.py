"""3-stage multi-model council orchestration. All functions accept model lists as parameters."""

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Awaitable, Callable, List, Dict, Any, Optional, Tuple
from .llm_client import (
    query_models_as_completed, query_model, query_model_stream,
)
from .config import COUNCIL_MODELS, CHAIRMAN_MODEL, FALLBACK_CHAIRMAN_MODELS
from .call_context import model_call_context
from . import chairman_prompts as _cp

# Optional async callback invoked as each council member's response lands, so
# callers (the streaming endpoint) can emit per-model progress events.
OnModel = Callable[[str, Dict[str, Any]], Awaitable[None]]
# Optional async callback for token-level streaming. Stage 1 tags each delta with
# its model id; Stage 3 (single chairman) streams the final answer directly.
OnStage1Delta = Callable[[str, str], Awaitable[None]]
OnDelta = Callable[[str], Awaitable[None]]


def build_user_message(text: str, image_data_urls: List[str] | None = None) -> Dict[str, Any]:
    """Build a chat-completions user message, multimodal when images are present.

    OpenRouter forwards either a string content (text-only) or a list of typed
    parts (multimodal). Non-vision models will receive only the text part —
    OpenRouter strips image parts they can't process. Vision models see both.
    """
    if not image_data_urls:
        return {"role": "user", "content": text}
    parts: list[Dict[str, Any]] = [{"type": "text", "text": text}]
    for url in image_data_urls:
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return {"role": "user", "content": parts}


async def stage1_collect_responses(
    user_query: str,
    council_models: List[str] | None = None,
    image_data_urls: List[str] | None = None,
    on_model: Optional[OnModel] = None,
    on_delta: Optional[OnStage1Delta] = None,
    effort_by_model: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    models = council_models if council_models is not None else COUNCIL_MODELS
    messages = [build_user_message(user_query, image_data_urls)]
    efforts = effort_by_model or {}

    with model_call_context(stage="stage1"):
        # When on_delta is set, stream each member's tokens (tagged with its model);
        # otherwise use the plain per-model fan-out. Either way we surface results as
        # each member finishes via on_model.
        async def _run(m: str):
            if on_delta is not None:
                async def _piece(text: str):
                    await on_delta(m, text)
                return m, await query_model_stream(m, messages, _piece, reasoning_effort=efforts.get(m))
            return m, await query_model(m, messages, reasoning_effort=efforts.get(m))

        results: List[Dict[str, Any]] = []
        tasks = [asyncio.create_task(_run(m)) for m in models]
        for coro in asyncio.as_completed(tasks):
            model, resp = await coro
            if resp is None:
                if on_model is not None:
                    await on_model(model, {"model": model, "failed": True})
                continue
            item = {"model": model, "response": resp.get("content", ""), "cost": resp.get("cost", 0.0)}
            results.append(item)
            if on_model is not None:
                # Hand the callback a cost-free copy; cost is stripped before clients.
                await on_model(model, {"model": model, "response": item["response"]})
        return results


async def stage2_collect_rankings(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    council_models: List[str] | None = None,
    on_model: Optional[OnModel] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    models = council_models if council_models is not None else COUNCIL_MODELS
    labels = [chr(65 + i) for i in range(len(stage1_results))]
    label_to_model = {
        f"Response {label}": result["model"]
        for label, result in zip(labels, stage1_results)
    }
    responses_text = "\n\n".join([
        f"Response {label}:\n{result['response']}"
        for label, result in zip(labels, stage1_results)
    ])
    ranking_prompt = f"""You are evaluating different responses to the following question:

Question: {user_query}

Here are the responses from different models (anonymized):

{responses_text}

Your task:
1. First, evaluate each response individually. For each response, explain what it does well and what it does poorly.
2. Then, at the very end of your response, provide a final ranking.

IMPORTANT: Your final ranking MUST be formatted EXACTLY as follows:
- Start with the line "FINAL RANKING:" (all caps, with colon)
- Then list the responses from best to worst as a numbered list
- Each line should be: number, period, space, then ONLY the response label (e.g., "1. Response A")
- Do not add any other text or explanations in the ranking section

Example of the correct format for your ENTIRE response:

Response A provides good detail on X but misses Y...
Response B is accurate but lacks depth on Z...
Response C offers the most comprehensive answer...

FINAL RANKING:
1. Response C
2. Response A
3. Response B

Now provide your evaluation and ranking:"""

    messages = [{"role": "user", "content": ranking_prompt}]
    stage2_results = []
    with model_call_context(stage="stage2"):
        async for model, resp in query_models_as_completed(models, messages):
            if resp is None:
                if on_model is not None:
                    await on_model(model, {"model": model, "failed": True})
                continue
            full_text = resp.get("content", "")
            item = {
                "model": model,
                "ranking": full_text,
                "parsed_ranking": parse_ranking_from_text(full_text),
                "cost": resp.get("cost", 0.0),
            }
            stage2_results.append(item)
            if on_model is not None:
                await on_model(model, {
                    "model": model,
                    "ranking": full_text,
                    "parsed_ranking": item["parsed_ranking"],
                })
    return stage2_results, label_to_model


async def stage3_synthesize_final(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    chairman_model: str | None = None,
    image_data_urls: List[str] | None = None,
    on_delta: Optional[OnDelta] = None,
    reasoning_effort: Optional[str] = None,
) -> Dict[str, Any]:
    chair = chairman_model if chairman_model is not None else CHAIRMAN_MODEL
    stage1_text = "\n\n".join([
        f"Model: {r['model']}\nResponse: {r['response']}" for r in stage1_results
    ])
    stage2_text = "\n\n".join([
        f"Model: {r['model']}\nRanking: {r['ranking']}" for r in stage2_results
    ])
    chairman_prompt = f"""You are the Chairman of an expert LLM council. Multiple AI models have provided responses to a user's question, and then ranked each other's responses.

Original Question: {user_query}

STAGE 1 - Individual Responses:
{stage1_text}

STAGE 2 - Peer Rankings:
{stage2_text}

Your task as Chairman is to synthesize all of this information into a single, comprehensive, accurate answer to the user's original question. Consider:
- The individual responses and their insights
- The peer rankings and what they reveal about response quality
- Any patterns of agreement or disagreement

Provide a clear, well-reasoned final answer that represents the council's collective wisdom:"""

    chairman_messages = [build_user_message(chairman_prompt, image_data_urls)]

    def _ok(r: Optional[Dict[str, Any]]) -> bool:
        return r is not None and bool((r.get("content") or "").strip())

    with model_call_context(stage="stage3"):
        # Primary attempt: the configured chairman (streamed when a delta sink exists).
        if on_delta is not None:
            response = await query_model_stream(chair, chairman_messages, on_delta, reasoning_effort=reasoning_effort)
            # An empty stream usually means a transient SSE error — retry once
            # non-streaming. A truly invalid/unavailable model fails again and we
            # fall through to the backups below.
            if not _ok(response):
                response = await query_model(chair, chairman_messages, reasoning_effort=reasoning_effort)
        else:
            response = await query_model(chair, chairman_messages, reasoning_effort=reasoning_effort)

        # Resilience: a single unavailable/invalid/retired chairman slug must never
        # leave the user with no answer (this once silently blanked Stage 3). Fall
        # back to known-good models; the returned "model" reflects whoever actually
        # synthesized, so the UI stays honest.
        if not _ok(response):
            for fallback in FALLBACK_CHAIRMAN_MODELS:
                if fallback == chair:
                    continue
                # Same effort as the configured chairman; unsupported models
                # ignore the field (OpenRouter drops it, direct routes gate on
                # supports_reasoning_effort).
                response = await query_model(fallback, chairman_messages, reasoning_effort=reasoning_effort)
                if _ok(response):
                    chair = fallback
                    break

    if not _ok(response):
        return {"model": chair, "response": "Error: Unable to generate final synthesis.", "cost": 0.0}
    return {"model": chair, "response": response.get("content", ""), "cost": response.get("cost", 0.0)}


def parse_ranking_from_text(ranking_text: str) -> List[str]:
    import re
    if "FINAL RANKING:" in ranking_text:
        parts = ranking_text.split("FINAL RANKING:")
        if len(parts) >= 2:
            section = parts[1]
            numbered = re.findall(r'\d+\.\s*Response [A-Z]', section)
            if numbered:
                return [re.search(r'Response [A-Z]', m).group() for m in numbered]
            return re.findall(r'Response [A-Z]', section)
    return re.findall(r'Response [A-Z]', ranking_text)


def pop_stage_cost(stage_data) -> float:
    """Sum and strip the per-call 'cost' field from stage results.

    Cost is tracked internally for billing but must not be persisted or
    exposed to clients (it would reveal raw provider cost / our margin).
    Mutates the passed structure in place to remove the 'cost' keys.
    """
    if isinstance(stage_data, dict):
        return float(stage_data.pop("cost", 0.0) or 0.0)
    total = 0.0
    for item in stage_data:
        total += float(item.pop("cost", 0.0) or 0.0)
    return total


def calculate_aggregate_rankings(
    stage2_results: List[Dict[str, Any]],
    label_to_model: Dict[str, str],
) -> List[Dict[str, Any]]:
    from collections import defaultdict
    model_positions: dict[str, list[int]] = defaultdict(list)
    for ranking in stage2_results:
        for pos, label in enumerate(parse_ranking_from_text(ranking["ranking"]), start=1):
            if label in label_to_model:
                model_positions[label_to_model[label]].append(pos)
    aggregate = [
        {"model": model, "average_rank": round(sum(pos) / len(pos), 2), "rankings_count": len(pos)}
        for model, pos in model_positions.items()
        if pos
    ]
    aggregate.sort(key=lambda x: x["average_rank"])
    return aggregate


async def run_full_council(
    user_query: str,
    council_models: List[str] | None = None,
    chairman_model: str | None = None,
    image_data_urls: List[str] | None = None,
    effort_by_model: Optional[Dict[str, str]] = None,
) -> Tuple[List, List, Dict, Dict]:
    models = council_models if council_models is not None else COUNCIL_MODELS
    chair = chairman_model if chairman_model is not None else CHAIRMAN_MODEL

    # Defensive self-heal: chairman must never also be a member (validated on
    # write, but legacy rows or future schema drift could violate this).
    if chair in models:
        models = [m for m in models if m != chair]

    stage1 = await stage1_collect_responses(
        user_query, models, image_data_urls, effort_by_model=effort_by_model,
    )
    if not stage1:
        return [], [], {"model": "error", "response": "All models failed to respond. Please try again."}, {}

    # Stage 2 (peer ranking) deliberately runs at default effort regardless of
    # the user's toggles so ranking quality stays consistent across turns.
    stage2, label_to_model = await stage2_collect_rankings(user_query, stage1, models)
    aggregate = calculate_aggregate_rankings(stage2, label_to_model)
    stage3 = await stage3_synthesize_final(
        user_query, stage1, stage2, chair, image_data_urls,
        reasoning_effort=(effort_by_model or {}).get(chair),
    )

    # Sum and strip internal cost tracking before returning to caller
    total_cost_usd = pop_stage_cost(stage1) + pop_stage_cost(stage2) + pop_stage_cost(stage3)

    metadata = {
        "label_to_model": label_to_model,
        "aggregate_rankings": aggregate,
        "total_cost_usd": total_cost_usd,
    }
    if effort_by_model:
        metadata["reasoning"] = {"high_effort_models": sorted(effort_by_model)}
    return stage1, stage2, stage3, metadata


def derive_title_from_prompt(user_query: str) -> str:
    """Instant, model-free title: the first line of the prompt, trimmed to a
    handful of words. Used as an immediate placeholder and as the fallback when
    the title model is unavailable — so a conversation is NEVER left as the
    generic 'New Conversation' once the user has actually asked something."""
    text = (user_query or "").strip().splitlines()[0].strip() if (user_query or "").strip() else ""
    if not text:
        return "New Conversation"
    words = text.split()
    title = " ".join(words[:8])
    return title[:47] + "…" if len(title) > 50 else title


# ---------------------------------------------------------------------------
# Chairman-as-Advisor (Option C) — clarifier + follow-up handlers
# ---------------------------------------------------------------------------

# Round count for in-chairman question screening. After this many rounds of
# back-and-forth, the chairman is forced to proceed with the best version
# of the question it can construct. Keeps the user from being stuck in an
# infinite clarification loop.
CHAIRMAN_MAX_CLARIFY_ROUNDS = 2


@dataclass(frozen=True)
class ClarifyResult:
    """Outcome of a chairman clarification call.

    `ready` is True when the chairman judged the question concrete enough
    to forward to the council. `clarified_question` carries the
    council-ready phrasing in that case (lightly polished or unchanged).
    `clarifying_questions` carries 1-3 questions for the user when more
    clarification is needed. `raw_content` is the chairman's full text
    response (for debugging / persistence). `cost_usd` is the cost of
    this single chairman call."""
    ready: bool
    clarifying_questions: List[str]
    clarified_question: str
    raw_content: str
    cost_usd: float


@dataclass(frozen=True)
class FollowupResult:
    """Outcome of a chairman-led follow-up call.

    `answer` is the user-facing response. When `suggests_council_rerun`
    is True, `rewritten_question` is a self-contained council-ready
    phrasing of what should be re-asked; the UI surfaces this for user
    approval before any fan-out happens. `rationale` is shown to the
    user as a tooltip explaining the rerun suggestion (or its absence).

    `failed` is True when the chairman call produced no usable text
    (provider returned nothing). Callers should escalate to the full
    council fan-out rather than surface `answer` to the user.
    """
    answer: str
    suggests_council_rerun: bool
    rewritten_question: Optional[str]
    rationale: str
    raw_content: str
    cost_usd: float
    failed: bool = False


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Best-effort JSON extraction from a chairman response.

    Tries in order: raw `json.loads`; fenced ```json...``` block;
    first balanced `{...}` substring. Returns None on total failure —
    caller should fall back to treating the response as free-form text."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    # Fenced code block
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    # First {...} substring (greedy from first { to last })
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start:end + 1]
        try:
            return json.loads(candidate)
        except Exception:
            return None
    return None


async def chairman_clarify(
    user_question: str,
    clarification_history: List[Dict[str, Any]],
    chairman_model: Optional[str] = None,
    round_number: int = 1,
    max_rounds: int = CHAIRMAN_MAX_CLARIFY_ROUNDS,
) -> ClarifyResult:
    """Ask the chairman whether `user_question` is council-ready.

    `clarification_history` is the back-and-forth so far inside the
    clarification loop (user/assistant turns from previous rounds).
    `round_number` is 1-indexed. When it exceeds `max_rounds`, the
    chairman's prompt is augmented to force `ready=True` regardless of
    how unclear the question still is — preventing infinite loops.

    Returns a ClarifyResult with parsed structured output, or a
    `ready=True` fallback that wraps the original question verbatim if
    the chairman call failed or its response couldn't be parsed (better
    to proceed to the council than to leave the user stuck)."""
    chair = chairman_model if chairman_model is not None else CHAIRMAN_MODEL
    messages = _cp.build_clarifier_messages(
        user_question, clarification_history, round_number, max_rounds,
    )
    with model_call_context(stage="clarify"):
        resp = await query_model(
            chair, messages, output_schema=_cp.CLARIFY_SCHEMA,
            # Clarifier is a trivial JSON decision ("is this question
            # ready?") — never needs deep reasoning. Without this, thinking
            # chairmen (Gemini 3.1 Pro Preview in particular) spend 30-60s
            # reasoning before producing the 50-byte JSON object, which the
            # user perceives as a stuck spinner because nothing else is on
            # screen until the council fans out. Short timeout matches:
            # if 45s isn't enough for a low-effort JSON, fast-fail to the
            # ready=True fallback rather than hanging for two minutes.
            reasoning_effort="low", timeout=45.0,
        )
    raw = (resp or {}).get("content") or ""
    cost = float((resp or {}).get("cost") or 0.0)
    parsed = _extract_json(raw)
    if parsed is None:
        # Fall through: treat as ready so we don't strand the user.
        # Quietly report to Sentry when the chairman call SUCCEEDED but
        # produced un-parseable content — that's a per-model schema-
        # compliance problem (very common on free-tier OpenRouter
        # chairmen) and we'd otherwise have no signal that this happens.
        if resp is not None and raw.strip():
            try:
                import sentry_sdk
                with sentry_sdk.push_scope() as scope:
                    scope.set_tag("chairman_model", chair)
                    scope.set_extra("raw_preview", raw[:500])
                    sentry_sdk.capture_message(
                        "chairman_clarify: non-JSON content; falling back to ready=True",
                        level="warning",
                    )
            except Exception:
                pass
        return ClarifyResult(
            ready=True,
            clarifying_questions=[],
            clarified_question=user_question,
            raw_content=raw,
            cost_usd=cost,
        )
    ready = bool(parsed.get("ready", True))
    questions_raw = parsed.get("clarifying_questions") or []
    clarifying_questions = [str(q) for q in questions_raw if isinstance(q, str) and q.strip()]
    clarified = parsed.get("clarified_question") or ""
    if not isinstance(clarified, str):
        clarified = ""
    # Safety: if the chairman says it's ready but didn't supply a
    # clarified question, fall back to the user's original wording.
    if ready and not clarified.strip():
        clarified = user_question
    return ClarifyResult(
        ready=ready,
        clarifying_questions=clarifying_questions,
        clarified_question=clarified,
        raw_content=raw,
        cost_usd=cost,
    )


async def chairman_followup(
    user_followup: str,
    prior_council_turns: List[Dict[str, Any]],
    chairman_only_turns: List[Dict[str, Any]],
    chairman_model: Optional[str] = None,
) -> FollowupResult:
    """Have the chairman answer a turn-2+ follow-up directly.

    `prior_council_turns` carries the full prior council runs in this
    conversation (each entry: {question, stage1, stage2, stage3}).
    `chairman_only_turns` carries the chairman-only follow-ups since
    the last council run (each entry: {question, answer,
    suggests_council_rerun, rationale}).

    Returns a FollowupResult with parsed structured output. On parse
    failure the chairman's full text is returned as the answer with
    suggests_council_rerun=False — graceful degradation rather than
    failing the request."""
    chair = chairman_model if chairman_model is not None else CHAIRMAN_MODEL
    messages = _cp.build_advisor_messages(
        user_followup, prior_council_turns, chairman_only_turns,
    )
    with model_call_context(stage="followup"):
        resp = await query_model(
            chair, messages, output_schema=_cp.FOLLOWUP_SCHEMA,
            # Same rationale as chairman_clarify above: the advisor is
            # answering from prior council context, not reasoning from
            # scratch. Low effort keeps the user from staring at a stuck
            # spinner before the chairman_only answer appears. If the
            # follow-up genuinely needs deep reasoning, the chairman's
            # suggests_council_rerun escalation path is the right tool —
            # not 60s of thinking inside what's supposed to be a fast
            # advisor turn.
            reasoning_effort="low", timeout=60.0,
        )
    raw = (resp or {}).get("content") or ""
    cost = float((resp or {}).get("cost") or 0.0)
    parsed = _extract_json(raw)
    if parsed is None:
        # Graceful degradation: use the model's free-form text as the
        # answer, never suggest a rerun (we can't trust the rewrite).
        # When even the raw text is empty (the chairman call itself
        # failed), signal failure so the caller can escalate to the
        # council fan-out instead of surfacing a canned apology.
        stripped = raw.strip()
        return FollowupResult(
            answer=stripped,
            suggests_council_rerun=False,
            rewritten_question=None,
            rationale="",
            raw_content=raw,
            cost_usd=cost,
            failed=not stripped,
        )
    answer = str(parsed.get("answer", "")).strip()
    suggests_rerun = bool(parsed.get("suggests_council_rerun", False))
    rewritten = parsed.get("rewritten_question")
    if rewritten is not None and not isinstance(rewritten, str):
        rewritten = None
    rationale = str(parsed.get("rationale", "")).strip()
    # Safety: rerun can't happen without a rewritten question.
    if suggests_rerun and not (rewritten and rewritten.strip()):
        suggests_rerun = False
        rewritten = None
    final_answer = answer or raw.strip()
    return FollowupResult(
        answer=final_answer,
        suggests_council_rerun=suggests_rerun,
        rewritten_question=(rewritten.strip() if rewritten else None),
        rationale=rationale,
        failed=not final_answer,
        raw_content=raw,
        cost_usd=cost,
    )


# ---------------------------------------------------------------------------
# Conversation-flow helpers — turn classification + chairman context
# ---------------------------------------------------------------------------


def _is_finalized_assistant(m: Any) -> bool:
    """True for assistant rows that represent a finished prior turn.

    Skips the `status='generating'` placeholder the request handler
    persists *before* spawning the background task — that row is the
    in-flight turn we're about to classify, not a prior turn. Without
    this guard, classify_turn() walks back from the end of the DB
    history, finds the placeholder (default turn_type='council_run'),
    and mis-routes a fresh first-turn chat to chairman_followup with
    empty context — producing "I do not have the council's previous
    responses on record for this query." """
    return (
        getattr(m, "role", None) == "assistant"
        and getattr(m, "status", "complete") == "complete"
    )


def classify_turn(messages: List[Any]) -> str:
    """Decide which Option C flow the next user message should hit.

    Returns one of:
      'first'             — no assistant turns yet OR last turn was a
                            council_run / chairman_only finishing point.
                            The Clarifier will screen the question; if it
                            decides ready, the council fires.
      'in_clarification'  — last assistant turn was a clarification round
                            (turn_type='clarification'). The user is
                            answering the chairman's clarifying questions;
                            continue the Clarifier loop.
      'followup'          — last assistant turn was a finished council_run
                            or chairman_only. Route to the Advisor.

    `messages` is the list of Message ORM rows for the conversation in
    chronological order (as get_messages returns)."""
    # Find the last finalized assistant message. User-only history → first
    # turn. Pending placeholders (status='generating') are skipped — see
    # _is_finalized_assistant for why.
    last_assistant = None
    for m in reversed(messages):
        if _is_finalized_assistant(m):
            last_assistant = m
            break
    if last_assistant is None:
        return "first"
    turn_type = getattr(last_assistant, "turn_type", "council_run")
    if turn_type == "clarification":
        return "in_clarification"
    return "followup"


def build_clarification_history(messages: List[Any]) -> List[Dict[str, Any]]:
    """Pull the clarification back-and-forth turns from `messages`, formatted
    as chat-style {role, content} pairs suitable for build_clarifier_messages.

    Walks backwards from the end and collects every contiguous run of
    user / clarification-assistant pairs. Stops at any non-clarification
    assistant turn (a prior council run starts a fresh conversation, so
    older clarification doesn't apply)."""
    history: List[Dict[str, Any]] = []
    # Identify the boundary: walk back to the most recent non-clarification
    # assistant message (or the start). Everything after it is the active
    # clarification block.
    boundary = 0
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        if _is_finalized_assistant(m) and getattr(m, "turn_type", "council_run") != "clarification":
            boundary = i + 1
            break
    for m in messages[boundary:]:
        role = getattr(m, "role", None)
        if role == "user":
            history.append({"role": "user", "content": getattr(m, "content", "") or ""})
        elif _is_finalized_assistant(m) and getattr(m, "turn_type", None) == "clarification":
            history.append({"role": "assistant", "content": getattr(m, "content", "") or ""})
    return history


def build_chairman_context(
    messages: List[Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Extract the chairman's context from the conversation: every prior
    council run (full Stage 1/2/3 payload) plus the chairman-only turns
    that happened since the most recent council run.

    Returns (prior_council_turns, chairman_only_turns) — shapes match what
    chairman_followup() / build_advisor_messages() expect."""
    prior_council_turns: List[Dict[str, Any]] = []
    chairman_only_turns: List[Dict[str, Any]] = []
    # Walk forward, pairing each council_run / chairman_only assistant
    # message with the user message immediately preceding it.
    last_user_content = ""
    for m in messages:
        role = getattr(m, "role", None)
        if role == "user":
            last_user_content = getattr(m, "content", "") or ""
            continue
        if not _is_finalized_assistant(m):
            continue
        turn_type = getattr(m, "turn_type", "council_run")
        if turn_type == "council_run":
            prior_council_turns.append({
                "question": last_user_content,
                "stage1": getattr(m, "stage1", None) or [],
                "stage2": getattr(m, "stage2", None) or [],
                "stage3": getattr(m, "stage3", None) or {},
            })
            # Council run starts a fresh chairman-only stack.
            chairman_only_turns = []
        elif turn_type == "chairman_only":
            meta = getattr(m, "metadata_", None) or {}
            chairman_only_turns.append({
                "question": last_user_content,
                "answer": getattr(m, "content", "") or "",
                "suggests_council_rerun": getattr(m, "escalation_suggested", False),
                "rationale": meta.get("rationale", ""),
            })
        # clarification turns are not chairman context — they're the screening
        # step that produced the question the council answered.
    return prior_council_turns, chairman_only_turns


# ---------------------------------------------------------------------------
# Title generation (unchanged)
# ---------------------------------------------------------------------------

async def generate_conversation_title(user_query: str) -> str:
    prompt = f"""Generate a very short title (3-5 words maximum) that summarizes the following question.
The title should be concise and descriptive. Do not use quotes or punctuation in the title.

Question: {user_query}

Title:"""
    with model_call_context(stage="title"):
        response = await query_model("google/gemini-2.5-flash", [{"role": "user", "content": prompt}], timeout=30.0)
    title = (response.get("content") if response else "") or ""
    title = title.strip().strip("\"'").splitlines()[0].strip() if title.strip() else ""
    # Fall back to a prompt-derived title (never the generic default) so an
    # unavailable/slow title model can't leave the chat untitled.
    if not title:
        return derive_title_from_prompt(user_query)
    return title[:47] + "…" if len(title) > 50 else title

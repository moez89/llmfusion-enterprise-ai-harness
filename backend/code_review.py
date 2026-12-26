"""Code Review orchestration — the 3-stage council applied to a whole repo.

Reuses the council engine wherever the shape matches:
- Stage 1: each member model independently reviews the packed repo (a fresh,
  review-specific prompt) — fanned out via `query_models_parallel`.
- Stage 2: the EXISTING anonymized peer-ranking (`stage2_collect_rankings`) is
  reused verbatim — reviewers blind-rank each other's reviews, which yields the
  same no-favorites consensus signal the Q&A flow produces.
- Stage 3: a code-review-specific chairman synthesis — dedupes findings across
  reviewers, groups by severity, and annotates each with how many reviewers
  raised it (the consensus = confidence differentiator).

The capability level (low/medium/high) is a single effort/depth dial applied to
whichever council the user picked — it sets the repo-context budget and the
per-model reasoning effort. It never swaps models.
"""

from typing import List, Dict, Any, Tuple

from .llm_client import query_models_parallel, query_model
from .call_context import model_call_context
from .council import (
    stage2_collect_rankings,
    calculate_aggregate_rankings,
    pop_stage_cost,
)
from .config import COUNCIL_MODELS, CHAIRMAN_MODEL
from .repo_ingest import (
    trim_packed_code,
    LOW_CHAR_BUDGET,
    MEDIUM_CHAR_BUDGET,
    HIGH_CHAR_BUDGET,
)

# Capability dial → context budget + reasoning effort + optional debate round.
CAPABILITY_LEVELS: Dict[str, Dict[str, Any]] = {
    "low": {"char_budget": LOW_CHAR_BUDGET, "reasoning_effort": None, "debate": False},
    "medium": {"char_budget": MEDIUM_CHAR_BUDGET, "reasoning_effort": "medium", "debate": False},
    "high": {"char_budget": HIGH_CHAR_BUDGET, "reasoning_effort": "high", "debate": False},
}
DEFAULT_LEVEL = "medium"


def resolve_level(level: str | None) -> str:
    lvl = (level or DEFAULT_LEVEL).lower()
    return lvl if lvl in CAPABILITY_LEVELS else DEFAULT_LEVEL


def build_review_prompt(tree: str, packed_code: str, focus: str | None, truncated: bool) -> str:
    """Stage 1 reviewer prompt: persona + repo tree + packed code + focus."""
    focus_line = (
        f"The user specifically wants you to focus on: {focus.strip()}\n\n"
        if focus and focus.strip()
        else "No specific focus was given — perform a broad architectural review.\n\n"
    )
    trunc_note = (
        "NOTE: The codebase was large, so only the most important files are "
        "included below. Judge what you can see and flag where missing context "
        "limits your confidence.\n\n"
        if truncated else ""
    )
    return f"""You are a senior software architect performing a thorough review of an entire codebase.

{focus_line}{trunc_note}Below is the project's file tree followed by the contents of its most important files.

PROJECT FILE TREE:
{tree}

SOURCE FILES:
{packed_code}

Review the codebase as a whole. Consider:
- Overall architecture and system design (layering, module boundaries, coupling, cohesion)
- Code quality, maintainability, and consistency of patterns
- Security issues and risky practices
- Performance and scalability concerns
- Bugs, correctness problems, and missing error handling
- Testing, observability, and operational readiness

Write your review as a clear, prioritised list of findings. For each finding give:
- A short title
- Severity: Critical / High / Medium / Low
- The file(s) or area involved
- Why it matters and a concrete recommendation

End with a brief overall assessment of the codebase's architectural health."""


def build_chairman_prompt(
    focus: str | None,
    tree: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
) -> str:
    """Stage 3 synthesis prompt: turn N independent reviews into one report."""
    reviews_text = "\n\n".join(
        f"=== Reviewer: {r['model']} ===\n{r['response']}" for r in stage1_results
    )
    rankings_text = "\n\n".join(
        f"=== {r['model']} ranked the reviews ===\n{r['ranking']}" for r in stage2_results
    )
    focus_line = (
        f"The user asked the council to focus on: {focus.strip()}\n\n"
        if focus and focus.strip() else ""
    )
    return f"""You are the Chairman of an LLM code-review council. Several AI reviewers independently reviewed the same codebase, then blind-ranked each other's reviews.

{focus_line}PROJECT FILE TREE (for grounding):
{tree}

INDIVIDUAL REVIEWS:
{reviews_text}

PEER RANKINGS OF THOSE REVIEWS:
{rankings_text}

Your job is to synthesise these into ONE authoritative code-review report. Specifically:
1. Merge and DEDUPLICATE findings that multiple reviewers raised.
2. For each finding, note the consensus level — how many of the reviewers raised it (e.g. "flagged by 4 of 5 reviewers"). Treat findings raised by several reviewers as high-confidence; treat lone observations as lower-confidence and label them as such.
3. Group findings by severity (Critical → High → Medium → Low), most important first. For each: the title, the file/area, why it matters, and a concrete recommended fix.
4. Resolve any disagreements between reviewers, explaining your reasoning briefly.
5. Finish with a concise executive summary of the codebase's overall architectural health and the top 3 things to fix first.

Produce a focused, actionable report — not a transcript. Use Markdown."""


async def synthesize_review_report(
    focus: str | None,
    tree: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]],
    chairman_model: str,
    reasoning_effort: str | None,
) -> Dict[str, Any]:
    prompt = build_chairman_prompt(focus, tree, stage1_results, stage2_results)
    with model_call_context(stage="code_review_stage3"):
        response = await query_model(
            chairman_model, [{"role": "user", "content": prompt}], reasoning_effort=reasoning_effort
        )
    if response is None:
        return {"model": chairman_model, "response": "Error: Unable to generate the final review report.", "cost": 0.0}
    return {"model": chairman_model, "response": response.get("content", ""), "cost": response.get("cost", 0.0)}


async def run_code_review(
    tree: str,
    packed_code: str,
    focus: str | None,
    council_models: List[str] | None = None,
    chairman_model: str | None = None,
    level: str | None = None,
    packed_truncated: bool = False,
) -> Tuple[List, List, Dict, Dict]:
    """Run the full 3-stage code review. Mirrors council.run_full_council's shape:
    returns (stage1, stage2, stage3, metadata) with internal costs summed into
    metadata['total_cost_usd'] and stripped from the stage payloads.
    """
    models = council_models if council_models is not None else COUNCIL_MODELS
    chair = chairman_model if chairman_model is not None else CHAIRMAN_MODEL
    if chair in models:
        models = [m for m in models if m != chair]

    lvl = resolve_level(level)
    cfg = CAPABILITY_LEVELS[lvl]
    effort = cfg["reasoning_effort"]

    # Trim the (HIGH-budget) packed dump to the selected level's budget.
    code, trimmed = trim_packed_code(packed_code, cfg["char_budget"])
    truncated = packed_truncated or trimmed

    # Stage 1 — independent reviews.
    review_prompt = build_review_prompt(tree, code, focus, truncated)
    with model_call_context(stage="code_review_stage1"):
        raw = await query_models_parallel(
            models, [{"role": "user", "content": review_prompt}], reasoning_effort=effort
        )
    stage1 = [
        {"model": m, "response": resp.get("content", ""), "cost": resp.get("cost", 0.0)}
        for m, resp in raw.items()
        if resp is not None
    ]
    if not stage1:
        return [], [], {"model": "error", "response": "All reviewers failed to respond. Please try again."}, {}

    # Stage 2 — reuse anonymized peer ranking. The "question" framing is the
    # review brief, so rankers judge which review is most useful.
    brief = f"Review of a codebase. Focus: {focus.strip()}" if focus and focus.strip() else "Overall code review of a codebase."
    stage2, label_to_model = await stage2_collect_rankings(brief, stage1, models)
    aggregate = calculate_aggregate_rankings(stage2, label_to_model)

    # Stage 3 — chairman synthesis into one report.
    stage3 = await synthesize_review_report(focus, tree, stage1, stage2, chair, effort)

    total_cost_usd = pop_stage_cost(stage1) + pop_stage_cost(stage2) + pop_stage_cost(stage3)

    metadata = {
        "label_to_model": label_to_model,
        "aggregate_rankings": aggregate,
        "capability_level": lvl,
        "context_truncated": truncated,
        "total_cost_usd": total_cost_usd,
    }
    return stage1, stage2, stage3, metadata

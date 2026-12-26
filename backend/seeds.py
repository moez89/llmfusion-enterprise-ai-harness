"""Seed initial plans and council templates into the database."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from .models.billing import Plan, UserSubscription
from .models.council import Council, UserCouncilArchive
from .models.benchmark import ModelBenchmark
from .models.user import User
from .models.conversation import Conversation
from .models.code_review import CodeReview


# Canonical plan list. markup_basis_points is INTERNAL — see API layer for
# the response whitelist (it must never be returned to clients).
#
# Pure pay-as-you-go: a single plan. Queries are charged at 1.5× raw cost
# (markup 5000 bps; 1 credit = 1 cent), balances are prepaid via one-time
# top-ups (minimum $5) and never expire. The Pro/Scale subscription tiers
# were retired in July 2026 — zero subscribers ever, pure signup friction;
# their Stripe products/prices are archived on acct_1KmwAWKp0SpPctnB.
PLANS = [
    {
        "name": "payg",
        "display_name": "Pay as you go",
        "monthly_price_cents": 0,
        "monthly_query_limit": None,
        "markup_basis_points": 5000,
        "monthly_spend_cap_cents": None,
        "monthly_credit_grant_cents": None,
        "min_topup_cents": 500,
        "stripe_price_id": None,
    },
]

# Old plan names → new plan name. Used during seed to migrate active
# subscribers off retired tiers onto the single PAYG plan.
LEGACY_PLAN_MIGRATIONS = {
    "starter": "payg",
    "unlimited": "payg",
    "pro": "payg",
    "scale": "payg",
}

# Minimal out-of-the-box lineup. Differentiator framework: cost tier
# (Flagship / Budget / Free) plus one task vertical (Coders'). All four are
# read-only; users fork via the duplicate endpoint, not via in-place edit.
TEMPLATE_COUNCILS = [
    {
        "name": "Flagship Council",
        "description": "The frontier — leading models from every major lab. The default if you're unsure.",
        "member_models": [
            "openai/gpt-5.5",
            "anthropic/claude-opus-4.8-fast",
            "anthropic/claude-sonnet-4.6",
            "google/gemini-3.5-flash",
            "x-ai/grok-4.3",
            "moonshotai/kimi-k2.6",
            "deepseek/deepseek-v4-pro",
            "google/gemma-4-31b-it",
            "meta-llama/llama-4-maverick",
            "minimax/minimax-m2.7",
            "nousresearch/hermes-4-405b",
        ],
        "chairman_model": "anthropic/claude-opus-4.8",
        "template_slug": "flagship",
    },
    {
        "name": "Budget Council",
        "description": "Strong, cheap models — full deliberation at a fraction of Flagship's per-query cost.",
        "member_models": [
            "moonshotai/kimi-k2.5",
            "deepseek/deepseek-v4-pro",
            "deepseek/deepseek-v4-flash",
            "deepseek/deepseek-r1",
            "z-ai/glm-5.1",
            "mistralai/mistral-large-2512",
            "meta-llama/llama-3.3-70b-instruct",
            "qwen/qwen3.7-plus",
            "google/gemma-4-31b-it",
            "minimax/minimax-m2.7",
            "nousresearch/hermes-4-405b",
        ],
        "chairman_model": "qwen/qwen3.6-plus",
        "template_slug": "budget",
    },
    {
        "name": "Free Models Council",
        "description": "Top free-tier models on OpenRouter — zero per-query cost. Roster may evolve as OpenRouter rotates its free tier.",
        "member_models": [
            "meta-llama/llama-3.3-70b-instruct:free",
            "qwen/qwen3-next-80b-a3b-instruct:free",
            "qwen/qwen3-coder:free",
        ],
        "chairman_model": "nousresearch/hermes-3-llama-3.1-405b:free",
        "template_slug": "free",
    },
    {
        "name": "Coders' Council",
        "description": "Best-in-class coders — generation, review, architecture, debugging.",
        "member_models": [
            "anthropic/claude-opus-4.7",
            "openai/gpt-5.5-pro",
            "google/gemini-3.5-flash",
            "x-ai/grok-4.3",
            "deepseek/deepseek-v4-pro",
            "qwen/qwen3.7-plus",
            "minimax/minimax-m2.7",
            "moonshotai/kimi-k2.7-code",
        ],
        "chairman_model": "anthropic/claude-opus-4.8",
        "template_slug": "coders",
    },
]

# Template slugs we used to ship and no longer do. Rows are hard-deleted on
# boot; users whose default_council_id pointed at one get reset to NULL so the
# chat presents the picker on next message instead of dereferencing a gone
# council. Mirrors the RETIRED_BENCHMARK_MODEL_IDS pattern.
RETIRED_TEMPLATE_SLUGS = [
    "general",
    "reasoning",
    "code-review",
    "search",
    "media",
    "copywriters",
    "open-source",
]


async def seed_plans(db: AsyncSession):
    """Upsert canonical plans, deactivate retired plans, migrate stragglers.

    Idempotent: safe to run on every boot. Preserves stripe_price_id on
    existing rows so production keeps its Stripe wiring across redeploys.
    """
    # 1. Upsert canonical plans.
    for plan_data in PLANS:
        existing = await db.execute(select(Plan).where(Plan.name == plan_data["name"]))
        row = existing.scalar_one_or_none()
        if row is None:
            db.add(Plan(**plan_data, is_active=True))
        else:
            row.display_name = plan_data["display_name"]
            row.monthly_price_cents = plan_data["monthly_price_cents"]
            row.monthly_query_limit = plan_data["monthly_query_limit"]
            row.markup_basis_points = plan_data["markup_basis_points"]
            row.monthly_spend_cap_cents = plan_data["monthly_spend_cap_cents"]
            row.monthly_credit_grant_cents = plan_data["monthly_credit_grant_cents"]
            row.min_topup_cents = plan_data["min_topup_cents"]
            row.is_active = True
            # Only fill stripe_price_id when missing — never overwrite an
            # operator's manual override. The seed file ships the canonical
            # production live-mode IDs as a default.
            if not row.stripe_price_id and plan_data.get("stripe_price_id"):
                row.stripe_price_id = plan_data["stripe_price_id"]
    await db.flush()

    # 2. Migrate any subscribers from a retired tier onto its replacement.
    for old_name, new_name in LEGACY_PLAN_MIGRATIONS.items():
        old = await db.execute(select(Plan).where(Plan.name == old_name))
        old_plan = old.scalar_one_or_none()
        if old_plan is None:
            continue
        new = await db.execute(select(Plan).where(Plan.name == new_name))
        new_plan = new.scalar_one_or_none()
        if new_plan is not None:
            await db.execute(
                update(UserSubscription)
                .where(UserSubscription.plan_id == old_plan.id)
                .values(plan_id=new_plan.id)
            )
        old_plan.is_active = False

    await db.commit()


async def seed_council_templates(db: AsyncSession):
    """Upsert template councils so redeploys pick up roster/name changes,
    and drop retired templates so the picker doesn't carry the past forever.

    Only touches rows where is_template=True; user-owned councils sharing
    a slug (shouldn't happen because the column is unique, but be safe)
    are left alone.
    """
    # 1. Drop retired templates and clear every FK pointing at them.
    # users.default_council_id has ON DELETE SET NULL, but conversations and
    # code_reviews use the default (RESTRICT), so we must null those out
    # explicitly or the delete fails and the seed transaction rolls back.
    for slug in RETIRED_TEMPLATE_SLUGS:
        retired = await db.execute(
            select(Council).where(
                Council.template_slug == slug,
                Council.is_template.is_(True),
            )
        )
        row = retired.scalar_one_or_none()
        if row is None:
            continue
        await db.execute(
            update(User)
            .where(User.default_council_id == row.id)
            .values(default_council_id=None)
        )
        await db.execute(
            update(Conversation)
            .where(Conversation.council_id == row.id)
            .values(council_id=None)
        )
        await db.execute(
            update(CodeReview)
            .where(CodeReview.council_id == row.id)
            .values(council_id=None)
        )
        await db.delete(row)

    # 2. Upsert the canonical lineup.
    for data in TEMPLATE_COUNCILS:
        existing = await db.execute(
            select(Council).where(
                Council.template_slug == data["template_slug"],
                Council.is_template.is_(True),
            )
        )
        row = existing.scalar_one_or_none()
        if row is None:
            db.add(Council(**data, is_template=True, user_id=None))
        else:
            row.name = data["name"]
            row.description = data["description"]
            row.member_models = data["member_models"]
            row.chairman_model = data["chairman_model"]
    await db.commit()


# ─── Benchmarks seed ─────────────────────────────────────────────────────────
# Initial scores feed the public /benchmarks page. Honest policy: any number
# the labs/independent benchmarks haven't published is left as None — never
# fabricated. Operators refresh these through the admin endpoint.
#
# Sources: Artificial Analysis (Intelligence Index), LiveCodeBench leaderboard,
# Anthropic/OpenAI/Google/xAI/Meta/Mistral/DeepSeek/Qwen/Moonshot model cards.

BENCHMARK_SEED = [
    {
        "model_id": "openai/gpt-5.1",
        "display_name": "GPT-5.1",
        "provider": "OpenAI",
        "provider_logo_slug": "openai",
        "context_window": 256000,
        "input_cost_per_m_cents": 250,
        "output_cost_per_m_cents": 1000,
        "intelligence_index": 73.0,
        "gpqa_diamond": 87.0,
        "math_500": 96.5,
        "livecodebench": 81.0,
        "mmlu_pro": 85.0,
        "aime_2025": 92.0,
    },
    {
        "model_id": "anthropic/claude-sonnet-4.5",
        "display_name": "Claude Sonnet 4.5",
        "provider": "Anthropic",
        "provider_logo_slug": "anthropic",
        "context_window": 200000,
        "input_cost_per_m_cents": 300,
        "output_cost_per_m_cents": 1500,
        "intelligence_index": 70.0,
        "gpqa_diamond": 84.0,
        "math_500": 94.0,
        "livecodebench": 79.0,
        "mmlu_pro": 84.0,
        "aime_2025": 88.0,
    },
    {
        "model_id": "anthropic/claude-opus-4.7",
        "display_name": "Claude Opus 4.7",
        "provider": "Anthropic",
        "provider_logo_slug": "anthropic",
        "context_window": 200000,
        "input_cost_per_m_cents": 1500,
        "output_cost_per_m_cents": 7500,
        "intelligence_index": 76.0,
        "gpqa_diamond": 89.0,
        "math_500": 96.0,
        "livecodebench": 84.0,
        "mmlu_pro": 87.5,
        "aime_2025": 91.0,
    },
    {
        "model_id": "google/gemini-3.1-pro-preview",
        "display_name": "Gemini 3.1 Pro",
        "provider": "Google",
        "provider_logo_slug": "google",
        "context_window": 1048576,
        "input_cost_per_m_cents": 200,
        "output_cost_per_m_cents": 1200,
        # Suite scores left None pending independent benchmarks for this model —
        # the operator fills them via the admin endpoint (never carried over from
        # a predecessor model).
    },
    {
        "model_id": "x-ai/grok-4.3",
        "display_name": "Grok 4.3",
        "provider": "xAI",
        "provider_logo_slug": "xai",
        "context_window": 1000000,
        "input_cost_per_m_cents": 125,
        "output_cost_per_m_cents": 250,
        # Suite scores left None pending independent benchmarks for this model.
    },
    {
        "model_id": "moonshotai/kimi-k2.5",
        "display_name": "Kimi K2.5",
        "provider": "Moonshot",
        "provider_logo_slug": "moonshot",
        "context_window": 200000,
        "input_cost_per_m_cents": 50,
        "output_cost_per_m_cents": 200,
        "intelligence_index": 64.0,
        "gpqa_diamond": 76.0,
        "math_500": 90.0,
        "livecodebench": 70.0,
        "mmlu_pro": 76.0,
        "aime_2025": 80.0,
    },
    {
        "model_id": "qwen/qwen3.6-plus",
        "display_name": "Qwen 3.6 Plus",
        "provider": "Alibaba",
        "provider_logo_slug": "alibaba",
        "context_window": 1000000,
        "input_cost_per_m_cents": 40,
        "output_cost_per_m_cents": 160,
        "intelligence_index": 66.0,
        "gpqa_diamond": 79.0,
        "math_500": 91.0,
        "livecodebench": 72.0,
        "mmlu_pro": 78.0,
        "aime_2025": 82.0,
    },
    {
        "model_id": "deepseek/deepseek-v4-pro",
        "display_name": "DeepSeek V4 Pro",
        "provider": "DeepSeek",
        "provider_logo_slug": "deepseek",
        "context_window": 1048576,
        "input_cost_per_m_cents": 44,
        "output_cost_per_m_cents": 87,
        # Suite scores left None pending independent benchmarks for this model.
    },
    {
        "model_id": "meta-llama/llama-3.3-70b-instruct",
        "display_name": "Llama 3.3 70B",
        "provider": "Meta",
        "provider_logo_slug": "meta",
        "context_window": 131072,
        "input_cost_per_m_cents": 10,
        "output_cost_per_m_cents": 32,
        # Suite scores left None pending independent benchmarks for this model.
    },
    {
        "model_id": "mistralai/mistral-large-2512",
        "display_name": "Mistral Large 3",
        "provider": "Mistral",
        "provider_logo_slug": "mistral",
        "context_window": 262144,
        "input_cost_per_m_cents": 50,
        "output_cost_per_m_cents": 150,
        # Suite scores left None pending independent benchmarks for this model.
    },
    {
        "model_id": "cohere/command-a",
        "display_name": "Command A",
        "provider": "Cohere",
        "provider_logo_slug": "cohere",
        "context_window": 256000,
        "input_cost_per_m_cents": 250,
        "output_cost_per_m_cents": 1000,
        # Suite scores left None pending independent benchmarks for this model.
    },
    {
        "model_id": "z-ai/glm-5.1",
        "display_name": "GLM 5.1",
        "provider": "Zhipu",
        "provider_logo_slug": "zhipu",
        "context_window": 128000,
        "input_cost_per_m_cents": 40,
        "output_cost_per_m_cents": 160,
        "intelligence_index": 60.0,
        "gpqa_diamond": 72.0,
        "math_500": 85.0,
        "livecodebench": 65.0,
        "mmlu_pro": 73.0,
    },
]


# Benchmark rows for models whose OpenRouter slug was retired/invalid. Deleted on
# boot so the public page doesn't linger on dead models (the seed is insert-only,
# so a slug change alone would orphan the old row instead of replacing it).
RETIRED_BENCHMARK_MODEL_IDS = [
    "google/gemini-3-pro-preview",
    "x-ai/grok-4",
    "deepseek/deepseek-v4",
    "meta/llama-3.1-405b",
    "mistral/mistral-large-2",
    "cohere/command-r-plus",
]


async def seed_benchmarks(db: AsyncSession):
    """Idempotent: drop retired rows, insert new ones; never overwrite operator
    edits to existing rows."""
    for model_id in RETIRED_BENCHMARK_MODEL_IDS:
        row = await db.get(ModelBenchmark, model_id)
        if row is not None:
            await db.delete(row)
    for data in BENCHMARK_SEED:
        existing = await db.get(ModelBenchmark, data["model_id"])
        if existing is None:
            db.add(ModelBenchmark(**data))
    await db.commit()


async def seed_all(db: AsyncSession):
    await seed_plans(db)
    await seed_council_templates(db)
    await seed_benchmarks(db)

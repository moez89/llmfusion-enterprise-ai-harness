"""Configuration for the LLM Fusion SaaS."""

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional
from dotenv import load_dotenv

load_dotenv()

# OpenRouter
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"


# --- LLM provider registry ------------------------------------------------
# Stage A wired every model through OpenRouter. Stage B adds direct OpenAI /
# Google / xAI entries (all OpenAI-compatible chat-completions APIs); Anthropic
# direct will land in Stage B.1 via the official `anthropic` SDK (its native
# Messages API isn't OpenAI-compatible). Callers go through backend/llm_client.py
# — no code outside this registry needs to change when a model is re-routed.

@dataclass(frozen=True)
class LLMProvider:
    name: str
    # Chat-completions endpoint for openai_compat providers. Unused for
    # anthropic_native (the SDK manages the URL).
    api_base: str
    api_key_env: str
    # When True, "openai/gpt-5.1" is sent to the provider as "gpt-5.1".
    # OpenRouter accepts the prefixed form; direct provider APIs do not.
    strip_provider_prefix: bool = False
    # Which backend in llm_client.py dispatches the call:
    #   "openai_compat"    — httpx POST to provider.api_base, OpenAI shape
    #   "anthropic_native" — official `anthropic` SDK, Messages API shape
    kind: str = "openai_compat"
    # Whether the provider accepts OpenRouter's `usage: {include: true}`
    # field for inline cost accounting. OpenRouter requires it; OpenAI,
    # Google, xAI ignore it silently; Fireworks rejects it with 400.
    # Default off — flip on per-provider when the API documents support.
    accepts_usage_include: bool = False
    # Whether the provider's OpenAI-compat endpoint accepts the
    # `reasoning: {effort: ...}` field. OpenRouter and most direct
    # providers (OpenAI, xAI, Anthropic-native, Fireworks, Alibaba)
    # honor or silently ignore it. Google's `generativelanguage.googleapis.com`
    # OpenAI-compat layer REJECTS it with 400 because Google's native
    # field is `thinking_config.thinking_budget`. Default on — flip off
    # when a provider is known to 400 on the field.
    supports_reasoning_effort: bool = True


@dataclass(frozen=True)
class ProviderRoute:
    """Per-model routing override.

    `outbound_id` lets a model use a different slug at the provider than its
    council ID — e.g. council says "openai/gpt-5.1", OpenAI's API wants
    "gpt-5.1"; council says "anthropic/claude-sonnet-4.5", Anthropic's API
    wants "claude-sonnet-4-5" (hyphens, not dots). When None, the provider's
    `strip_provider_prefix` flag decides.

    `input_price_per_1m_usd` / `output_price_per_1m_usd` are used to compute
    cost from token counts for direct providers that don't return a
    `usage.cost` field. Set both to 0.0 to skip cost tracking on this model
    (it will then bill $0 — only do this knowingly).

    `supports_effort` gates the reasoning-effort dial. Sonnet 4.5 and Haiku
    4.5 reject `output_config.effort` with a 400; Opus 4.6+ and most
    OpenAI-compat models accept it.

    `requires_streaming` forces calls to go through the streaming endpoint
    even when the caller used the non-streaming query path. Some providers
    (notably Together AI for Qwen 3.6 Plus) return 400 on non-streaming.

    `max_tokens_default`, when set, is forwarded as `max_tokens` on the
    outbound request. Thinking-mode models (Kimi K2.5/K2.6, Qwen 3.6 Plus,
    GLM 5.1) spend most of their token budget on internal reasoning before
    emitting user-visible content, so they need explicit headroom — leaving
    the provider's default risks empty replies.

    `enable_prompt_caching` opts the route into Anthropic's auto-caching
    (top-level `cache_control: ephemeral`). Default off because most call
    sites in this codebase fan out to N different models once each — no
    same-model repeats means caching is wasted spend. Flip on for routes
    where the same Anthropic model sees a growing/repeated prefix:
    multi-turn support tickets, and (eventually) the context-aware council.
    Has no effect on non-Anthropic providers (they have their own caching
    rules or none at all).

    `extra_payload` is merged into the outbound JSON body on openai_compat
    routes. Escape hatch for provider-specific flags that don't fit a
    typed field — e.g. Alibaba's `enable_thinking: false` to bypass
    Qwen/GLM thinking mode (5–6× speedup measured live). Ignored on the
    anthropic_native backend (use SDK kwargs instead).

    `pricing_source` is the URL the input/output rates were copied from —
    ideally the provider's own pricing page. Drives provenance: anyone
    auditing a charge can follow the link back to the source. Falls back
    to `RATE_PROVIDER_SOURCES[provider.name].pricing_url` (see
    backend/rate_sources.py) when None.

    `pricing_last_updated` is the ISO date (YYYY-MM-DD) the rates were
    last verified against `pricing_source`. The Sunday rate-card check
    (.github/workflows/check-rate-cards.yml → scripts/check_rate_cards.py)
    flags entries older than RATE_CARD_STALENESS_DAYS for manual review.

    `pricing_confidence` is how much we trust the rate is what the
    upstream provider actually charges us:
      - "high"   — rate was copied from THIS provider's own pricing page
                   AND the route's API hits that same provider directly.
                   We charged ourselves the same number the vendor's
                   pricing page shows, with no reseller in between.
      - "medium" — rate copied from a vendor pricing page but the API
                   call goes through a different reseller, so the
                   invoice rate may not match (e.g. Z.ai model billed
                   through Alibaba MaaS).
      - "low"    — no local rate; the route falls back to whatever
                   `usage.cost` arrives in the response (OpenRouter).
                   Reliable per-call, but we haven't independently
                   verified the number against the vendor's pricing page.
    Default "low" so an un-annotated route is flagged, not silently
    trusted.
    """
    provider: "LLMProvider"
    outbound_id: Optional[str] = None
    input_price_per_1m_usd: float = 0.0
    output_price_per_1m_usd: float = 0.0
    supports_effort: bool = True
    requires_streaming: bool = False
    max_tokens_default: Optional[int] = None
    enable_prompt_caching: bool = False
    extra_payload: Optional[Dict[str, Any]] = None
    pricing_source: Optional[str] = None
    pricing_last_updated: Optional[str] = None
    pricing_confidence: str = "low"


OPENROUTER_PROVIDER = LLMProvider(
    name="openrouter",
    api_base=OPENROUTER_API_URL,
    api_key_env="OPENROUTER_API_KEY",
    strip_provider_prefix=False,
    accepts_usage_include=True,
)

# Direct providers — all OpenAI-compatible chat-completions APIs.
# Anthropic is intentionally absent here; it gets its own SDK-native backend
# in Stage B.1. xAI and Google both expose OpenAI-compat endpoints alongside
# their native APIs; the URLs below are the OpenAI-compat ones.
OPENAI_DIRECT_PROVIDER = LLMProvider(
    name="openai_direct",
    api_base="https://api.openai.com/v1/chat/completions",
    api_key_env="OPENAI_API_KEY",
    strip_provider_prefix=True,
)
GOOGLE_DIRECT_PROVIDER = LLMProvider(
    name="google_direct",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    api_key_env="GOOGLE_API_KEY",
    strip_provider_prefix=True,
    # Google's OpenAI-compat layer 400s on `reasoning: {effort: ...}`
    # — verified in production (Sentry , 10 events
    # in 9h after PR #65 added reasoning_effort=low to clarifier/
    # follow-up calls). Their native equivalent is
    # `thinking_config.thinking_budget`, but the compat layer doesn't
    # accept the OpenAI field. Strip it here; the OpenRouter fallback
    # route still applies the dial via OR's native-API translation.
    supports_reasoning_effort=False,
)
XAI_DIRECT_PROVIDER = LLMProvider(
    name="xai_direct",
    api_base="https://api.x.ai/v1/chat/completions",
    api_key_env="XAI_API_KEY",
    strip_provider_prefix=True,
)

# Fast-inference providers for open-weight models (Kimi, Qwen, GLM).
# Both expose OpenAI-compatible /v1/chat/completions endpoints.
# Adding a self-hosted vLLM deployment (or DeepInfra, Modal, etc.) later is
# just another LLMProvider with the same kind="openai_compat" — no client
# code change required.
FIREWORKS_DIRECT_PROVIDER = LLMProvider(
    name="fireworks_direct",
    api_base="https://api.fireworks.ai/inference/v1/chat/completions",
    api_key_env="FIREWORKS_API_KEY",
    strip_provider_prefix=False,  # Fireworks uses opaque "accounts/.../models/X" slugs
)
TOGETHER_DIRECT_PROVIDER = LLMProvider(
    name="together_direct",
    api_base="https://api.together.xyz/v1/chat/completions",
    api_key_env="TOGETHER_API_KEY",
    strip_provider_prefix=False,  # Together uses its own slugs (e.g. "Qwen/Qwen3.6-Plus")
)

# Alibaba Cloud Model Studio (DashScope) — workspace-specific MaaS endpoint.
# `DASHSCOPE_API_BASE` is the full chat-completions URL with the workspace ID
# embedded (it's NOT the public DashScope endpoint — each workspace gets its
# own host). Falls back to the public international endpoint when unset; in
# practice production should always have the workspace URL set.
ALIBABA_DASHSCOPE_PROVIDER = LLMProvider(
    name="alibaba_dashscope",
    api_base=os.getenv(
        "DASHSCOPE_API_BASE",
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
    ),
    api_key_env="DASHSCOPE_API_KEY",
    strip_provider_prefix=True,  # council slug "qwen/qwen3.6-plus" → "qwen3.6-plus"
)

# Anthropic — the official `anthropic` SDK manages the URL/auth, so
# api_base is informational and api_key_env documents which env var the
# SDK reads (ANTHROPIC_API_KEY by convention).
ANTHROPIC_DIRECT_PROVIDER = LLMProvider(
    name="anthropic_direct",
    api_base="https://api.anthropic.com/v1/messages",
    api_key_env="ANTHROPIC_API_KEY",
    strip_provider_prefix=True,
    kind="anthropic_native",
)

DEFAULT_LLM_PROVIDER: LLMProvider = OPENROUTER_PROVIDER

# Per-model overrides. When a model appears here it goes direct to the
# provider instead of through OpenRouter — removing the ~5% OpenRouter
# margin and the proxy hop. Models NOT listed here continue through
# OpenRouter unchanged.
#
# Pricing here drives billing math via _compute_cost() → pop_stage_cost()
# → compute_charge_cents(). Direct providers don't return usage.cost, so
# without correct per-1M prices, every direct call would bill $0.
# Verified June 2026 against each provider's public pricing.
#
# NOTE on Gemini: pricing doubles above a 200K-token prompt
# ($4/$18). The route stores a single rate, so we use the dominant
# (≤200K) tier. A handful of very long Stage 3 chairman calls will
# under-bill the customer by a small fraction — acceptable trade-off
# vs. over-billing the typical case. Revisit if chairman context grows.
#
# Anthropic models also go direct via the official `anthropic` SDK.
# Note the outbound IDs use hyphens (Anthropic's API convention) while the
# council slugs use dots (OpenRouter's convention).
MODEL_PROVIDER_OVERRIDES: Dict[str, ProviderRoute] = {
    "openai/gpt-5.1": ProviderRoute(
        provider=OPENAI_DIRECT_PROVIDER,
        outbound_id="gpt-5.1",
        input_price_per_1m_usd=1.25,
        output_price_per_1m_usd=10.00,
        pricing_source="https://openai.com/api/pricing/",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "openai/gpt-5.5": ProviderRoute(
        provider=OPENAI_DIRECT_PROVIDER,
        outbound_id="gpt-5.5",
        input_price_per_1m_usd=5.00,
        output_price_per_1m_usd=30.00,
        pricing_source="https://openai.com/api/pricing/",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "google/gemini-3.1-pro-preview": ProviderRoute(
        provider=GOOGLE_DIRECT_PROVIDER,
        outbound_id="gemini-3.1-pro-preview",
        input_price_per_1m_usd=2.00,
        output_price_per_1m_usd=12.00,
        pricing_source="https://ai.google.dev/gemini-api/docs/pricing",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "x-ai/grok-4.3": ProviderRoute(
        provider=XAI_DIRECT_PROVIDER,
        outbound_id="grok-4.3",
        input_price_per_1m_usd=1.25,
        output_price_per_1m_usd=2.50,
        pricing_source="https://docs.x.ai/docs/models",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "anthropic/claude-sonnet-4.5": ProviderRoute(
        provider=ANTHROPIC_DIRECT_PROVIDER,
        outbound_id="claude-sonnet-4-5",
        input_price_per_1m_usd=3.00,
        output_price_per_1m_usd=15.00,
        supports_effort=False,  # Sonnet 4.5 rejects output_config.effort
        # Stage D interim: caching infrastructure on ahead of Option C
        # (context-aware council). Today's Stage 2/3 single-call pattern
        # means cache_creation is paid on every call ≥1024 input tokens
        # with no reads to offset — a ~25% input-cost premium. Trade-off
        # acceptable as preparation for Option C, after which subsequent
        # turns will read the cache at 10% and the premium pays back.
        enable_prompt_caching=True,
        pricing_source="https://www.anthropic.com/pricing#api",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "anthropic/claude-haiku-4.5": ProviderRoute(
        provider=ANTHROPIC_DIRECT_PROVIDER,
        outbound_id="claude-haiku-4-5",
        input_price_per_1m_usd=1.00,
        output_price_per_1m_usd=5.00,
        supports_effort=False,  # Haiku 4.5 rejects output_config.effort
        # Stage D (Option B): support assistant is the only place Haiku is
        # called repeatedly with a growing shared prefix (system + ticket
        # transcript). Caching only activates once the prefix clears
        # Haiku's 4096-token minimum — typically turn 5+ — but pays back
        # ~85% on the prefix portion from then on. Has no effect on
        # short tickets.
        enable_prompt_caching=True,
        pricing_source="https://www.anthropic.com/pricing#api",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "anthropic/claude-opus-4.8": ProviderRoute(
        provider=ANTHROPIC_DIRECT_PROVIDER,
        outbound_id="claude-opus-4-8",
        input_price_per_1m_usd=5.00,
        output_price_per_1m_usd=25.00,
        # See note on claude-sonnet-4.5 above re: interim caching.
        enable_prompt_caching=True,
        pricing_source="https://www.anthropic.com/pricing#api",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    # Stage C: open-weight council members on fast-inference providers.
    # All three are thinking-mode models — they spend most of max_tokens on
    # internal reasoning before emitting content, so max_tokens_default=8000
    # is enough headroom for typical Stage 1/2 replies (measured runs use
    # 1500-3700 tokens of thinking on Together).
    # Kimi K2.5 is NOT served by Fireworks under the conventional
    # `accounts/fireworks/models/kimi-k2p5` slug — that path 404s in
    # production (verified via the model_call_logs failure trace). Together
    # does host it (`moonshotai/Kimi-K2.5`), so the direct primary points
    # there; Fireworks stays primary only for the models it actually serves
    # (kimi-k2.7-code, qwen3.7-plus). If Fireworks later deploys K2.5, add it
    # back as a fallback with the verified slug.
    "moonshotai/kimi-k2.5": ProviderRoute(
        provider=TOGETHER_DIRECT_PROVIDER,
        outbound_id="moonshotai/Kimi-K2.5",
        input_price_per_1m_usd=0.60,
        output_price_per_1m_usd=3.00,
        requires_streaming=True,  # Together serves K2.5 streaming-only
        max_tokens_default=8000,
        pricing_source="https://www.together.ai/pricing",
        pricing_last_updated="2026-06-13",
        pricing_confidence="medium",
    ),
    "qwen/qwen3.6-plus": ProviderRoute(
        provider=ALIBABA_DASHSCOPE_PROVIDER,
        outbound_id="qwen3.6-plus",
        # Direct-vendor pricing matches what Together charged; Token Plan
        # subscribers also get a 1M-token free allowance against this.
        input_price_per_1m_usd=0.50,
        output_price_per_1m_usd=3.00,
        max_tokens_default=8000,
        # Disable thinking mode — measured 6.3× speedup (49s → 7.8s) and
        # ~10× fewer output tokens (~2500 → ~220) for typical Stage 1
        # answers. The model still produces coherent direct answers; we
        # just skip the verbose internal reasoning trace. Use
        # reasoning_effort to re-enable for hard tasks if needed.
        extra_payload={"enable_thinking": False},
        # Alibaba's OpenAI-compat layer emits prompt_tokens_details.cached_tokens
        # automatically (no cache_control field needed) — caching kicks in when
        # the same prefix is seen again within the cache window.
        pricing_source="https://www.alibabacloud.com/help/en/model-studio/billing-for-model-studio",
        pricing_last_updated="2026-06-01",
        pricing_confidence="high",
    ),
    "z-ai/glm-5.1": ProviderRoute(
        provider=ALIBABA_DASHSCOPE_PROVIDER,
        outbound_id="glm-5.1",
        # Z.ai vendor pricing; Alibaba MaaS resale price not separately
        # documented but bills via Token Plan allowance — adjust here if
        # the first real Alibaba invoice shows a different rate.
        input_price_per_1m_usd=0.98,
        output_price_per_1m_usd=3.08,
        max_tokens_default=8000,
        # Same trick as Qwen — disables Qwen/GLM thinking mode for
        # ~5.6× speedup and ~12× fewer output tokens. Re-enable later
        # via reasoning_effort if hard tasks regress.
        extra_payload={"enable_thinking": False},
        # Confidence is MEDIUM, not HIGH: the rate above is from Z.ai's
        # own pricing page, but billing actually flows through the
        # Alibaba MaaS reseller — whose GLM resale rate isn't separately
        # documented. The Alibaba invoice may differ; until we see one,
        # treat this number as best-effort.
        pricing_source="https://docs.z.ai/guides/overview/pricing",
        pricing_last_updated="2026-06-01",
        pricing_confidence="medium",
    ),
    # Day-zero Fireworks serverless additions (Jun 2026).
    "qwen/qwen3.7-plus": ProviderRoute(
        provider=FIREWORKS_DIRECT_PROVIDER,
        outbound_id="accounts/fireworks/models/qwen3p7-plus",
        input_price_per_1m_usd=0.50,
        output_price_per_1m_usd=3.00,
        max_tokens_default=8000,
        pricing_source="https://fireworks.ai/pricing",
        pricing_last_updated="2026-06-13",
        pricing_confidence="medium",
    ),
    "moonshotai/kimi-k2.7-code": ProviderRoute(
        provider=FIREWORKS_DIRECT_PROVIDER,
        outbound_id="accounts/fireworks/models/kimi-k2p7-code",
        input_price_per_1m_usd=0.60,
        output_price_per_1m_usd=3.00,
        max_tokens_default=8000,
        pricing_source="https://fireworks.ai/pricing",
        pricing_last_updated="2026-06-13",
        pricing_confidence="medium",
    ),
}

# Per-model fallback routes. When a model's primary provider (from
# MODEL_PROVIDER_OVERRIDES) fails, these intermediate routes are tried in
# order before the implicit OpenRouter backstop. Only models with a real
# alternative provider need an entry — absence means "straight to OpenRouter".
#
# This addresses the TODO from PR #63: ordered chains beyond [direct, openrouter]
# so open-weight models can fail over to a different fast-inference provider
# (lower latency and cost than OpenRouter) before falling all the way back.
#
# Ordering within each chain is by expected speed (fastest first). The weekly
# provider-catalog check (scripts/check_provider_catalog.py) validates that
# every model has at least MIN_PROVIDERS_PER_MODEL and at most
# MAX_PROVIDERS_PER_MODEL providers in its full route chain.
MIN_PROVIDERS_PER_MODEL = 2
MAX_PROVIDERS_PER_MODEL = 5

MODEL_FALLBACK_ROUTES: Dict[str, list] = {
    # Qwen 3.7 Plus: Fireworks → DashScope → Together → OpenRouter (4)
    "qwen/qwen3.7-plus": [
        ProviderRoute(
            provider=ALIBABA_DASHSCOPE_PROVIDER,
            outbound_id="qwen3.7-plus",
            input_price_per_1m_usd=0.50,
            output_price_per_1m_usd=3.00,
            max_tokens_default=8000,
            extra_payload={"enable_thinking": False},
            pricing_source="https://www.alibabacloud.com/help/en/model-studio/billing-for-model-studio",
            pricing_last_updated="2026-06-13",
            pricing_confidence="medium",
        ),
        ProviderRoute(
            provider=TOGETHER_DIRECT_PROVIDER,
            outbound_id="Qwen/Qwen3.7-Plus",
            input_price_per_1m_usd=0.50,
            output_price_per_1m_usd=3.00,
            requires_streaming=True,
            max_tokens_default=8000,
            pricing_source="https://www.together.ai/pricing",
            pricing_last_updated="2026-06-13",
            pricing_confidence="medium",
        ),
    ],
    # Qwen 3.6 Plus: DashScope → Fireworks → Together → OpenRouter (4)
    "qwen/qwen3.6-plus": [
        ProviderRoute(
            provider=FIREWORKS_DIRECT_PROVIDER,
            outbound_id="accounts/fireworks/models/qwen3p6-plus",
            input_price_per_1m_usd=0.50,
            output_price_per_1m_usd=3.00,
            max_tokens_default=8000,
            pricing_source="https://fireworks.ai/pricing",
            pricing_last_updated="2026-06-13",
            pricing_confidence="medium",
        ),
        ProviderRoute(
            provider=TOGETHER_DIRECT_PROVIDER,
            outbound_id="Qwen/Qwen3.6-Plus",
            input_price_per_1m_usd=0.50,
            output_price_per_1m_usd=3.00,
            requires_streaming=True,
            max_tokens_default=8000,
            pricing_source="https://www.together.ai/pricing",
            pricing_last_updated="2026-06-13",
            pricing_confidence="medium",
        ),
    ],
    # Kimi K2.5: Together (direct primary, see MODEL_PROVIDER_OVERRIDES) →
    # OpenRouter. Fireworks is intentionally absent — it 404s for this model.
    # Kimi K2.7 Code: Fireworks → Together → OpenRouter (3)
    "moonshotai/kimi-k2.7-code": [
        ProviderRoute(
            provider=TOGETHER_DIRECT_PROVIDER,
            outbound_id="moonshotai/Kimi-K2.7-Code",
            input_price_per_1m_usd=0.60,
            output_price_per_1m_usd=3.00,
            requires_streaming=True,
            max_tokens_default=8000,
            pricing_source="https://www.together.ai/pricing",
            pricing_last_updated="2026-06-13",
            pricing_confidence="medium",
        ),
    ],
}

# Default council (fallback when no council_id is set).
# NOTE: these must be CURRENT, callable OpenRouter slugs — an invalid/retired
# slug 404s and (for the chairman) silently blanks the final synthesis. Verify
# against https://openrouter.ai/api/v1/models before changing.
COUNCIL_MODELS = [
    "openai/gpt-5.1",
    "google/gemini-3.1-pro-preview",
    "anthropic/claude-sonnet-4.5",
    "x-ai/grok-4.3",
    "moonshotai/kimi-k2.5",
    "qwen/qwen3.6-plus",
    "z-ai/glm-5.1",
]
CHAIRMAN_MODEL = "google/gemini-3.1-pro-preview"
# Backup chairmen: if the configured chairman is unavailable/invalid at runtime,
# Stage 3 falls back to these (in order) so the user always gets a synthesis
# instead of "Unable to generate final synthesis". Must be valid OpenRouter slugs.
FALLBACK_CHAIRMAN_MODELS = [
    m.strip() for m in os.getenv(
        "FALLBACK_CHAIRMAN_MODELS", "anthropic/claude-opus-4.8,openai/gpt-5.5"
    ).split(",") if m.strip()
]

# Option C — chairman-as-advisor (context-aware council) kill switch.
# When False (default), every conversation turn fans out to the full council
# as before — preserves the legacy single-flow behavior the frontend knows
# how to render. When True, turn-1 questions go through chairman_clarify
# first, and turn-2+ follow-ups go to chairman_followup alone. Flip to True
# only after frontend Phase 1B ships (renderers for clarification +
# chairman_only assistant turns, plus the council-rerun escalation button).
# Until then, leaving this False prevents user-visible blank messages
# when the chairman path persists `content` on an assistant row that the
# old UI ignores in favor of stage1/2/3.
CONTEXT_AWARE_COUNCIL_ENABLED = os.getenv(
    "CONTEXT_AWARE_COUNCIL_ENABLED", "false"
).strip().lower() in ("true", "1", "yes", "on")

# Database
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://llmfusion:llmfusion@localhost:5432/llmfusion"
)

# JWT
_BAD_JWT = "change-me-in-production-use-64-random-chars"
_JWT_RAW = os.getenv("JWT_SECRET_KEY", _BAD_JWT)
if _JWT_RAW == _BAD_JWT:
    # Test runner and local dev can bypass by setting FUSION_DEV_MODE=1,
    # or by running inside pytest (PYTEST_CURRENT_TEST is set).
    if not os.environ.get("FUSION_DEV_MODE") and not os.environ.get("PYTEST_CURRENT_TEST"):
        raise RuntimeError(
            "JWT_SECRET_KEY unset or still has its development default. "
            "Set it to a 32+ char random string, or set FUSION_DEV_MODE=1 "
            "for local/dev/test use. Generate one with:\n"
            "  python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )
del _BAD_JWT
JWT_SECRET_KEY = _JWT_RAW
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15
# Long, rotating refresh window so active browsers (incl. Brave/Safari that block
# third-party cookies) stay signed in. The frontend also stores tokens in
# localStorage and refreshes them on a sliding basis, so this is effectively
# "logged in as long as you keep using it".
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "90"))

# MFA — Fernet key for encrypting TOTP secrets at rest. Generate with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# When blank, MFA setup endpoints return 503 (secrets are never stored in plaintext).
MFA_ENCRYPTION_KEY = os.getenv("MFA_ENCRYPTION_KEY", "")

# Stripe

# App
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
# Public base URL of THIS backend — used to build the GitHub App Setup URL.
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8001")

# Max conversation folders a user may create. A single limit for everyone —
# the per-plan keying went away with the subscription tiers (pure PAYG).
DEFAULT_FOLDER_LIMIT = 10


# OAuth — Google and GitHub sign-in/sign-up.
GOOGLE_OAUTH_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
GOOGLE_OAUTH_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
GITHUB_OAUTH_CLIENT_ID = os.getenv("GITHUB_OAUTH_CLIENT_ID", "")
GITHUB_OAUTH_CLIENT_SECRET = os.getenv("GITHUB_OAUTH_CLIENT_SECRET", "")
OAUTH_STATE_TOKEN_EXPIRE_MINUTES = 10

# GitHub App — lets users connect and review their PRIVATE repos in Code Review.
# A GitHub App (not an OAuth App) so users grant read-only Contents on only the
# repos they choose; we store the installation id and mint short-lived
# installation tokens from the app private key (no long-lived token at rest).
# When these are unset the integration is disabled (API reports configured=false).
# The app's "Setup URL" must point at {BACKEND_URL}/api/github/setup.
GITHUB_APP_ID = os.getenv("GITHUB_APP_ID", "")
GITHUB_APP_SLUG = os.getenv("GITHUB_APP_SLUG", "")  # app URL slug, for the install link
GITHUB_APP_PRIVATE_KEY = os.getenv("GITHUB_APP_PRIVATE_KEY", "")  # PEM (\n-escaped is fine)
# Optional HMAC secret for GitHub App webhooks (used by the PR-diff track later).
GITHUB_APP_WEBHOOK_SECRET = os.getenv("GITHUB_APP_WEBHOOK_SECRET", "")
ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://localhost:3000"
    ).split(",") if o.strip()
]

# Cookies — secure flags must be enabled in production (HTTPS) so auth works
# across the frontend/api subdomains. Locally these default to dev-safe values.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in ("true", "1", "yes")
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")
# e.g. ".llmfusion.app" lets the cookie be shared across app + api subdomains.
COOKIE_DOMAIN = os.getenv("COOKIE_DOMAIN") or None

# Pricing: defensive fallback markup over OpenRouter cost, used only when a
# query is metered without a plan row. The real rate lives on each plan
# (markup_basis_points = 5000 → 1.5×, the universal PAYG-credit rate).

# reCAPTCHA Enterprise (score-based / invisible) — gates signup against bots.
# When not fully configured (local/dev), verification is skipped so signup works.
# Provision the keys with scripts/setup_recaptcha_enterprise.sh.
RECAPTCHA_ENTERPRISE_PROJECT_ID = os.getenv("RECAPTCHA_ENTERPRISE_PROJECT_ID", "")
RECAPTCHA_ENTERPRISE_API_KEY = os.getenv("RECAPTCHA_ENTERPRISE_API_KEY", "")
# Public site key — the SAME value the frontend bakes in as VITE_RECAPTCHA_SITE_KEY.
RECAPTCHA_SITE_KEY = os.getenv("RECAPTCHA_SITE_KEY", "")
RECAPTCHA_MIN_SCORE = float(os.getenv("RECAPTCHA_MIN_SCORE", "0.5"))
RECAPTCHA_ACTION = os.getenv("RECAPTCHA_ACTION", "signup")

# Referral program — social handles surfaced on the "Refer & Earn" page.
# Set these to the real accounts; defaults are placeholders.
X_HANDLE = os.getenv("X_HANDLE", "llmfusion")
INSTAGRAM_HANDLE = os.getenv("INSTAGRAM_HANDLE", "llmfusion")
# LinkedIn company-page slug (the part after /company/), e.g. "llmfusion".
LINKEDIN_HANDLE = os.getenv("LINKEDIN_HANDLE", "llmfusion")

# Admin allowlist — comma-separated emails with write access to the public
# benchmarks table (and any future admin-only surfaces). Compared lowercase.
ADMIN_EMAILS = {
    e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "support@llmfusion.app").split(",") if e.strip()
}

# Klaviyo — email marketing platform. Signups are synced to KLAVIYO_SIGNUPS_LIST_ID
# so we have an audience for product-update campaigns. When either value is blank
# the integration is a no-op (signup still succeeds).
KLAVIYO_API_KEY = os.getenv("KLAVIYO_API_KEY", "")
KLAVIYO_SIGNUPS_LIST_ID = os.getenv("KLAVIYO_SIGNUPS_LIST_ID", "")

# Support assistant ("Alex") — single, cheap model used for both the user-facing
# reply and the follow-up classification call.
SUPPORT_MODEL = os.getenv("SUPPORT_MODEL", "anthropic/claude-haiku-4.5")

# Resend transactional email. Two flows use it today: email verification on
# signup, and support-ticket handoffs to a human.
#
# EMAIL_FROM_ADDRESS is the From for ALL outbound mail and MUST be on a domain
# verified in Resend — otherwise Resend rejects the send with a 403 before it
# ever appears in the dashboard (this is the classic "no email and nothing in
# the log" symptom). It defaults to SUPPORT_EMAIL_ADDRESS for backward
# compatibility; in production point it at a verified sender.
#
# SUPPORT_EMAIL_ADDRESS is the shared support inbox — the To (and reply-to) for
# handoff emails so the transcript lands with a human.
#
# Leave RESEND_API_KEY blank in dev to skip emails entirely.
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
SUPPORT_EMAIL_ADDRESS = os.getenv("SUPPORT_EMAIL_ADDRESS", "support@llmfusion.app")
EMAIL_FROM_ADDRESS = os.getenv("EMAIL_FROM_ADDRESS", SUPPORT_EMAIL_ADDRESS)

# Observability
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
SENTRY_ENVIRONMENT = os.getenv("SENTRY_ENVIRONMENT", "production")
SENTRY_TRACES_SAMPLE_RATE = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.1"))

# Legacy JSON storage path (for migration script only)
DATA_DIR = "data/conversations"

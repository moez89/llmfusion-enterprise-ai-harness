"""Directory of rate providers and the public pricing pages we trust.

Every per-model rate in ``MODEL_PROVIDER_OVERRIDES`` (see ``config.py``)
ultimately traces back to one of the entries below. The model-level
``pricing_source`` field on a ``ProviderRoute`` overrides this directory
when it points to a model-specific page; the fallback resolves through
the provider name registered in ``LLMProvider.name``.

Edit this file when adding a new upstream provider — keep the model
override and the directory entry in sync so the Sunday rate-card check
(``scripts/check_rate_cards.py``) can vouch for both.
"""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class RateSource:
    """A trusted source-of-truth for one upstream provider's prices.

    ``provider_name`` matches ``LLMProvider.name`` in ``config.py`` —
    that's the join key used by the staleness checker and any UI that
    wants to surface "where did this rate come from".

    ``pricing_url`` is the page humans would visit to re-verify a rate.
    Always prefer the vendor's own pricing page over a third-party
    aggregator (OpenRouter is the one documented exception — it returns
    ``usage.cost`` inline so we trust its number on a per-call basis).

    ``docs_url`` is optional API/model documentation, surfaced when a
    pricing claim needs a wider citation than the price page alone.

    ``notes`` captures gotchas that aren't obvious from the URL — tiered
    pricing, free-tier carve-outs, regional differences, etc.
    """

    provider_name: str
    display_name: str
    pricing_url: str
    docs_url: Optional[str] = None
    notes: Optional[str] = None


# Keyed by ``LLMProvider.name`` from backend/config.py. Keep additions
# alphabetical within their group for readability.
RATE_PROVIDER_SOURCES: Dict[str, RateSource] = {
    "openrouter": RateSource(
        provider_name="openrouter",
        display_name="OpenRouter",
        pricing_url="https://openrouter.ai/models",
        docs_url="https://openrouter.ai/docs",
        notes=(
            "Per-call cost arrives inline in ``usage.cost`` — we bill that "
            "directly instead of multiplying tokens × per-1M rates. The "
            "pricing_url is only used to spot-check, not to drive billing."
        ),
    ),
    "openai_direct": RateSource(
        provider_name="openai_direct",
        display_name="OpenAI (direct)",
        pricing_url="https://openai.com/api/pricing/",
        docs_url="https://platform.openai.com/docs/models",
    ),
    "google_direct": RateSource(
        provider_name="google_direct",
        display_name="Google AI Studio / Gemini API",
        pricing_url="https://ai.google.dev/gemini-api/docs/pricing",
        docs_url="https://ai.google.dev/gemini-api/docs/models",
        notes=(
            "Gemini pricing tiers above a 200K-token prompt — the route "
            "stores a single rate (the ≤200K tier); see config.py note."
        ),
    ),
    "anthropic_direct": RateSource(
        provider_name="anthropic_direct",
        display_name="Anthropic (direct)",
        pricing_url="https://www.anthropic.com/pricing#api",
        docs_url="https://docs.anthropic.com/en/docs/about-claude/models",
        notes=(
            "Prompt caching changes effective input price (0.10× for "
            "reads, 1.25× for writes); _compute_cost() applies those "
            "multipliers per call when ``enable_prompt_caching`` is set."
        ),
    ),
    "xai_direct": RateSource(
        provider_name="xai_direct",
        display_name="xAI (Grok)",
        pricing_url="https://docs.x.ai/docs/models",
        docs_url="https://docs.x.ai/docs/overview",
    ),
    "fireworks_direct": RateSource(
        provider_name="fireworks_direct",
        display_name="Fireworks AI",
        pricing_url="https://fireworks.ai/pricing",
        docs_url="https://docs.fireworks.ai/getting-started/introduction",
    ),
    "together_direct": RateSource(
        provider_name="together_direct",
        display_name="Together AI",
        pricing_url="https://www.together.ai/pricing",
        docs_url="https://docs.together.ai/docs/introduction",
        notes=(
            "Used as a fallback provider for Kimi and Qwen open-weight "
            "models (MODEL_FALLBACK_ROUTES). Together requires streaming "
            "mode (requires_streaming=True) for some models."
        ),
    ),
    "cerebras_direct": RateSource(
        provider_name="cerebras_direct",
        display_name="Cerebras Inference",
        pricing_url="https://www.cerebras.ai/pricing",
        docs_url="https://inference-docs.cerebras.ai/",
        notes=(
            "Not yet wired into config.py — no LLMProvider or "
            "MODEL_PROVIDER_OVERRIDES entry exists. Listed here so the "
            "rate source is pre-vetted when we add a Cerebras-hosted "
            "open-weight model in the future."
        ),
    ),
    "alibaba_dashscope": RateSource(
        provider_name="alibaba_dashscope",
        display_name="Alibaba Cloud Model Studio (DashScope)",
        pricing_url="https://www.alibabacloud.com/help/en/model-studio/billing-for-model-studio",
        docs_url="https://www.alibabacloud.com/help/en/model-studio/",
        notes=(
            "Token Plan subscribers receive a 1M-token monthly free "
            "allowance per supported model. The free allowance is a "
            "supplier-side benefit — customer billing still uses the "
            "list price on the model's ProviderRoute."
        ),
    ),
}


def get_rate_source(provider_name: str) -> Optional[RateSource]:
    """Look up the directory entry for a provider name, or None when
    unregistered. Callers in the staleness checker treat None as a
    failure — every active provider must be registered here."""
    return RATE_PROVIDER_SOURCES.get(provider_name)


# Sunday rate-card check (.github/workflows/check-rate-cards.yml) treats
# any entry with ``pricing_last_updated`` older than this as stale and
# opens a tracking issue. Policy: re-verify every rate every 21 days
# even when the number is unchanged — bumping the date is the audit
# signal that someone laid eyes on the vendor page.
RATE_CARD_STALENESS_DAYS = 21

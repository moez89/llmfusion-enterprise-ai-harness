"""Per-model call telemetry — one row per individual LLM API call.

Captures everything needed to answer operational questions:

  - Who failed and when (status, error_class, error_message)
  - How fast each model is (latency_ms, ttft_ms)
  - How much each call cost (cost_usd) and how many tokens it burned
    (prompt/completion/cache_read/cache_creation)
  - Which stage of which conversation it served (stage, conversation_id,
    message_id, user_id)
  - Which provider actually answered (provider_name, outbound_model_id)
    — useful when the same council slug is rerouted between providers

The model_slug field is the canonical council ID (e.g.
"anthropic/claude-sonnet-4.5"); outbound_model_id is what was actually
sent to the upstream provider after route translation (e.g.
"claude-sonnet-4-5" when going direct to Anthropic). Keeping both lets
analytics group by council intent OR by upstream cost center.

Writes are best-effort and dispatched as background tasks — telemetry
must never fail a user-facing request. See llm_client._record_call.
"""

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Float, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base


class ModelCallLog(Base):
    __tablename__ = "model_call_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Request context — populated from contextvars set at the FastAPI endpoint.
    # All optional so that off-request calls (CLI, scripts) still log cleanly.
    user_id: Mapped[str | None] = mapped_column(String(36), index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(36), index=True)
    message_id: Mapped[str | None] = mapped_column(String(36), index=True)

    # Stage identifies *which* sub-flow of *which* product surface this call
    # served. Free-form string to keep the catalog open; common values:
    #   'stage1' | 'stage2' | 'stage3'          — council fan-out
    #   'clarify' | 'followup'                  — chairman-as-advisor
    #   'support_reply' | 'support_classify'    — support assistant
    #   'code_review_stage1' | 'code_review_stage2' | 'code_review_stage3'
    #   'title'                                 — conversation title generator
    stage: Mapped[str | None] = mapped_column(String(48), index=True)

    # Model identity. model_slug is canonical (council-side); outbound_model_id
    # is what actually went over the wire after route.outbound_id translation;
    # provider_name is route.provider.name (e.g. "anthropic_direct").
    model_slug: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    outbound_model_id: Mapped[str | None] = mapped_column(String(128))
    provider_name: Mapped[str | None] = mapped_column(String(64))

    # Outcome. status='success' means we got a usable response (non-empty
    # content for non-streaming, or any deltas for streaming). status='failed'
    # means an exception was caught; error_class is the Python exception class
    # name and error_message is a truncated repr (<= 2000 chars).
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="success")
    error_class: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)

    # Performance. latency_ms is the total request duration (client-observed
    # wall clock). ttft_ms is "time to first token" — only populated on
    # streaming calls; equals latency_ms for non-streaming.
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    ttft_ms: Mapped[int | None] = mapped_column(Integer)

    # Tokens. prompt_tokens / completion_tokens follow OpenAI naming; the
    # Anthropic backend maps input_tokens / output_tokens onto these. Cache
    # fields populate only when caching applies (Anthropic ephemeral cache;
    # Moonshot/Alibaba auto cache surfaces here in prompt_cached_tokens).
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    prompt_cached_tokens: Mapped[int | None] = mapped_column(Integer)        # OpenAI-shape cache read
    cache_read_input_tokens: Mapped[int | None] = mapped_column(Integer)     # Anthropic-shape
    cache_creation_input_tokens: Mapped[int | None] = mapped_column(Integer) # Anthropic-shape

    # Cost in USD, pre-markup — same value _compute_cost returns into the
    # legacy stage payloads (which now strip it on persistence via
    # pop_stage_cost). Stored here so per-model cost is recoverable.
    cost_usd: Mapped[float | None] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

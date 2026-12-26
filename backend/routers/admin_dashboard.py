"""Admin activity dashboard — platform-wide usage analytics.

Single endpoint returning summary stats, model/provider breakdowns, daily cost
history, recent activity, top users, and signup trends. Gated by require_admin.
Accepts an optional `days` query param for a global date-range filter.
"""

import asyncio
import os
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import require_admin
from ..config import ADMIN_EMAILS
from ..database import get_db, AsyncSessionLocal
from ..models.billing import QueryLog, CreditTransaction
from ..models.model_call_log import ModelCallLog
from ..models.user import User
from ..repositories.billing_repo import SIGNUP_FREE_CREDIT_CENTS, REFERRAL_REWARD_DESCRIPTION

router = APIRouter(prefix="/api/admin/dashboard", tags=["admin-dashboard"])

# Short-lived in-process cache. The dashboard aggregates a lot of rows, so
# re-running the whole thing on every range toggle / Refresh made the UI feel
# sluggish. Cache the assembled payload per `days` bucket for a few seconds so
# repeated views and quick range flips are instant; the TTL keeps it fresh
# enough for an ops dashboard. Cleared implicitly by process restart.
_DASH_CACHE_TTL_SECONDS = float(os.getenv("ADMIN_DASHBOARD_CACHE_TTL", "30"))
_dash_cache: dict[Optional[int], tuple[float, dict]] = {}


def _date_filter(col, range_start: Optional[datetime]):
    return [col >= range_start] if range_start else []


def _admin_email_filter():
    """Build a WHERE clause excluding admin/test emails from user counts."""
    if not ADMIN_EMAILS:
        return []
    return [func.lower(User.email).notin_(ADMIN_EMAILS)]


async def _model_health(db: AsyncSession, range_start: Optional[datetime]) -> dict:
    """Aggregate per-model operational metrics from model_call_logs.

    Returns a single payload (summary + per-model + per-stage + recent
    failures) the dashboard renders in one section. Uses Postgres-native
    `percentile_cont` for accurate P50/P95 latencies — computing those
    client-side would require pulling every row into memory.

    Range-filter is parameterized; the SQL is templated only on whether
    a date filter applies (no user input is interpolated)."""
    params: dict = {}
    if range_start is not None:
        date_where = " AND created_at >= :since"
        params["since"] = range_start
    else:
        date_where = ""

    # ── Per-model rollup ────────────────────────────────────────────────
    per_model_sql = text(f"""
        SELECT
            model_slug,
            provider_name,
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status = 'success') AS successes,
            COUNT(*) FILTER (WHERE status = 'failed') AS failures,
            COALESCE(SUM(cost_usd), 0) AS total_cost_usd,
            COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
            COALESCE(SUM(completion_tokens), 0) AS total_completion_tokens,
            COALESCE(SUM(cache_read_input_tokens), 0) AS total_cache_read_tokens,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms)
                FILTER (WHERE status = 'success') AS p50_latency_ms,
            percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)
                FILTER (WHERE status = 'success') AS p95_latency_ms,
            percentile_cont(0.5) WITHIN GROUP (ORDER BY ttft_ms)
                FILTER (WHERE status = 'success' AND ttft_ms IS NOT NULL) AS p50_ttft_ms,
            percentile_cont(0.95) WITHIN GROUP (ORDER BY ttft_ms)
                FILTER (WHERE status = 'success' AND ttft_ms IS NOT NULL) AS p95_ttft_ms,
            MAX(created_at) FILTER (WHERE status = 'failed') AS last_failure_at
        FROM model_call_logs
        WHERE 1=1{date_where}
        GROUP BY model_slug, provider_name
        ORDER BY total DESC
    """)
    per_model_result = await db.execute(per_model_sql, params)
    per_model = [
        {
            "model_slug": row.model_slug,
            "provider_name": row.provider_name,
            "total": int(row.total),
            "successes": int(row.successes),
            "failures": int(row.failures),
            "success_rate": (float(row.successes) / float(row.total)) if row.total else None,
            "p50_latency_ms": int(row.p50_latency_ms) if row.p50_latency_ms is not None else None,
            "p95_latency_ms": int(row.p95_latency_ms) if row.p95_latency_ms is not None else None,
            "p50_ttft_ms": int(row.p50_ttft_ms) if row.p50_ttft_ms is not None else None,
            "p95_ttft_ms": int(row.p95_ttft_ms) if row.p95_ttft_ms is not None else None,
            "total_cost_usd": float(row.total_cost_usd or 0),
            "total_prompt_tokens": int(row.total_prompt_tokens or 0),
            "total_completion_tokens": int(row.total_completion_tokens or 0),
            "total_cache_read_tokens": int(row.total_cache_read_tokens or 0),
            "last_failure_at": row.last_failure_at.isoformat() if row.last_failure_at else None,
        }
        for row in per_model_result.all()
    ]

    # ── Per-stage rollup ────────────────────────────────────────────────
    per_stage_sql = text(f"""
        SELECT
            COALESCE(stage, 'unknown') AS stage,
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status = 'failed') AS failures,
            AVG(latency_ms) FILTER (WHERE status = 'success') AS avg_latency_ms,
            COALESCE(SUM(cost_usd), 0) AS total_cost_usd
        FROM model_call_logs
        WHERE 1=1{date_where}
        GROUP BY stage
        ORDER BY total DESC
    """)
    per_stage_result = await db.execute(per_stage_sql, params)
    per_stage = [
        {
            "stage": row.stage,
            "total": int(row.total),
            "failures": int(row.failures),
            "avg_latency_ms": int(row.avg_latency_ms) if row.avg_latency_ms is not None else None,
            "total_cost_usd": float(row.total_cost_usd or 0),
        }
        for row in per_stage_result.all()
    ]

    # ── Summary stats (overall) ─────────────────────────────────────────
    summary_sql = text(f"""
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE status = 'failed') AS failures,
            AVG(latency_ms) FILTER (WHERE status = 'success') AS avg_latency_ms,
            COALESCE(SUM(cost_usd), 0) AS total_cost_usd
        FROM model_call_logs
        WHERE 1=1{date_where}
    """)
    s = (await db.execute(summary_sql, params)).first()
    summary = {
        "total_calls": int(s.total) if s else 0,
        "failures": int(s.failures) if s else 0,
        "success_rate": (float(s.total - s.failures) / float(s.total)) if s and s.total else None,
        "avg_latency_ms": int(s.avg_latency_ms) if s and s.avg_latency_ms is not None else None,
        "total_cost_usd": float(s.total_cost_usd or 0) if s else 0.0,
    }

    # ── Recent failures (last 20) ───────────────────────────────────────
    recent_failures_sql = text(f"""
        SELECT
            mcl.created_at,
            mcl.stage,
            mcl.model_slug,
            mcl.provider_name,
            mcl.error_class,
            mcl.error_message,
            mcl.latency_ms,
            u.email AS user_email
        FROM model_call_logs mcl
        LEFT JOIN users u ON u.id = mcl.user_id
        WHERE mcl.status = 'failed'{date_where.replace('created_at', 'mcl.created_at')}
        ORDER BY mcl.created_at DESC
        LIMIT 20
    """)
    failures_result = await db.execute(recent_failures_sql, params)
    recent_failures = [
        {
            "created_at": row.created_at.isoformat(),
            "stage": row.stage,
            "model_slug": row.model_slug,
            "provider_name": row.provider_name,
            "error_class": row.error_class,
            "error_message": row.error_message,
            "latency_ms": int(row.latency_ms) if row.latency_ms is not None else None,
            "user_email": row.user_email or "—",
        }
        for row in failures_result.all()
    ]

    return {
        "summary": summary,
        "per_model": per_model,
        "per_stage": per_stage,
        "recent_failures": recent_failures,
    }


async def _core_sections(db: AsyncSession, range_start, now, today_start) -> dict:
    """Every dashboard aggregation except model health. Runs on its own
    session so it executes concurrently with _model_health (see get_dashboard),
    which shaves the cold-load latency the ops dashboard used to pay in full
    on every range change."""
    def date_filter(col):
        return [col >= range_start] if range_start else []

    # ── Summary stats ───────────────────────────────────────────────────────
    total_queries = int(
        (await db.execute(
            select(func.count()).select_from(QueryLog).where(*date_filter(QueryLog.created_at))
        )).scalar() or 0
    )
    total_cost_cents = int(
        (await db.execute(
            select(func.coalesce(func.sum(QueryLog.total_cost_cents), 0))
            .where(*date_filter(QueryLog.created_at))
        )).scalar() or 0
    )
    active_users = int(
        (await db.execute(
            select(func.count(func.distinct(QueryLog.user_id)))
            .where(*date_filter(QueryLog.created_at))
        )).scalar() or 0
    )
    queries_today = int(
        (await db.execute(
            select(func.count()).select_from(QueryLog)
            .where(QueryLog.created_at >= today_start)
        )).scalar() or 0
    )

    # ── User signups (always excludes admin emails) ─────────────────────────
    admin_filters = _admin_email_filter()

    total_real_users = int(
        (await db.execute(
            select(func.count()).select_from(User).where(*admin_filters)
        )).scalar() or 0
    )
    signups_in_range = int(
        (await db.execute(
            select(func.count()).select_from(User)
            .where(*admin_filters, *date_filter(User.created_at))
        )).scalar() or 0
    ) if range_start else total_real_users

    # ── Financial overview ────────────────────────────────────────────────────
    signup_credits_cents = total_real_users * SIGNUP_FREE_CREDIT_CENTS

    referral_credits_cents = int(
        (await db.execute(
            select(func.coalesce(func.sum(CreditTransaction.amount_cents), 0))
            .where(
                CreditTransaction.description == REFERRAL_REWARD_DESCRIPTION,
                *date_filter(CreditTransaction.created_at),
            )
        )).scalar() or 0
    )

    total_free_credits_cents = signup_credits_cents + referral_credits_cents

    revenue_cents = int(
        (await db.execute(
            select(func.coalesce(func.sum(CreditTransaction.amount_cents), 0))
            .where(
                CreditTransaction.stripe_payment_intent_id.isnot(None),
                *date_filter(CreditTransaction.created_at),
            )
        )).scalar() or 0
    )

    provider_cost_cents = int(
        (await db.execute(
            select(func.coalesce(func.sum(QueryLog.raw_cost_cents), 0))
            .where(*date_filter(QueryLog.created_at))
        )).scalar() or 0
    )

    # ── Model & provider breakdown ──────────────────────────────────────────
    logs_query = select(QueryLog.models_used, QueryLog.total_cost_cents)
    if range_start:
        logs_query = logs_query.where(QueryLog.created_at >= range_start)
    all_logs = (await db.execute(logs_query)).all()

    model_stats: dict[str, dict] = defaultdict(lambda: {"query_count": 0, "total_cost_cents": 0})
    for models_used, cost_cents in all_logs:
        if not models_used:
            continue
        per_model_cost = cost_cents // len(models_used) if len(models_used) > 0 else 0
        remainder = cost_cents - (per_model_cost * len(models_used))
        for i, model in enumerate(models_used):
            model_stats[model]["query_count"] += 1
            model_stats[model]["total_cost_cents"] += per_model_cost + (1 if i < remainder else 0)

    model_breakdown = sorted(
        [{"model": m, **s} for m, s in model_stats.items()],
        key=lambda x: x["total_cost_cents"],
        reverse=True,
    )

    provider_agg: dict[str, dict] = defaultdict(lambda: {"query_count": 0, "total_cost_cents": 0})
    for entry in model_breakdown:
        provider = entry["model"].split("/")[0] if "/" in entry["model"] else entry["model"]
        provider_agg[provider]["query_count"] += entry["query_count"]
        provider_agg[provider]["total_cost_cents"] += entry["total_cost_cents"]

    provider_breakdown = sorted(
        [{"provider": p, **s} for p, s in provider_agg.items()],
        key=lambda x: x["total_cost_cents"],
        reverse=True,
    )

    # ── Platform breakdown (web vs api) ───────────────────────────────────
    platform_query = (
        select(
            QueryLog.source,
            func.count().label("query_count"),
            func.coalesce(func.sum(QueryLog.total_cost_cents), 0).label("total_cost_cents"),
        )
        .group_by(QueryLog.source)
        .order_by(func.sum(QueryLog.total_cost_cents).desc())
    )
    if range_start:
        platform_query = platform_query.where(QueryLog.created_at >= range_start)
    platform_result = await db.execute(platform_query)
    platform_breakdown = [
        {
            "platform": row.source or "unknown",
            "query_count": int(row.query_count),
            "total_cost_cents": int(row.total_cost_cents),
        }
        for row in platform_result.all()
    ]

    # ── Cost by platform provider (upstream gateway) ──────────────────────
    # Sourced from model_call_logs.provider_name (route.provider.name) — the
    # actual gateway that served each LLM call: "openrouter" vs the direct
    # integrations ("google_direct", "openai_direct", "anthropic_direct", …).
    # This is distinct from provider_breakdown (model vendor namespace parsed
    # from the slug) and platform_breakdown (query source: web vs api). cost_usd
    # is the pre-markup amount actually paid to that gateway.
    gateway_query = (
        select(
            ModelCallLog.provider_name,
            func.count().label("call_count"),
            func.coalesce(func.sum(ModelCallLog.cost_usd), 0.0).label("total_cost_usd"),
        )
        .group_by(ModelCallLog.provider_name)
        .order_by(func.coalesce(func.sum(ModelCallLog.cost_usd), 0.0).desc())
    )
    if range_start:
        gateway_query = gateway_query.where(ModelCallLog.created_at >= range_start)
    gateway_result = await db.execute(gateway_query)
    gateway_breakdown = [
        {
            "provider_name": row.provider_name or "unknown",
            "call_count": int(row.call_count),
            "total_cost_usd": float(row.total_cost_usd or 0.0),
        }
        for row in gateway_result.all()
    ]

    # ── Daily cost ──────────────────────────────────────────────────────────
    chart_start = range_start or (now - timedelta(days=30))
    recent_logs_result = await db.execute(
        select(QueryLog.created_at, QueryLog.total_cost_cents)
        .where(QueryLog.created_at >= chart_start)
        .order_by(QueryLog.created_at)
    )
    daily: dict[str, dict] = defaultdict(lambda: {"query_count": 0, "total_cost_cents": 0})
    for created_at, cost_cents in recent_logs_result.all():
        day = created_at.strftime("%Y-%m-%d")
        daily[day]["query_count"] += 1
        daily[day]["total_cost_cents"] += cost_cents

    daily_cost = [
        {"date": d, "query_count": s["query_count"], "total_cost_cents": s["total_cost_cents"]}
        for d, s in sorted(daily.items())
    ]

    # ── Recent activity ─────────────────────────────────────────────────────
    recent_query = (
        select(QueryLog, User.email)
        .join(User, User.id == QueryLog.user_id, isouter=True)
        .order_by(QueryLog.created_at.desc())
        .limit(50)
    )
    if range_start:
        recent_query = recent_query.where(QueryLog.created_at >= range_start)
    recent_result = await db.execute(recent_query)
    recent_activity = [
        {
            "id": log.id,
            "user_email": email or "—",
            "models_used": log.models_used,
            "cost_cents": log.total_cost_cents,
            "source": log.source,
            "created_at": log.created_at.isoformat(),
        }
        for log, email in recent_result.all()
    ]

    # ── Top users ───────────────────────────────────────────────────────────
    top_query = (
        select(
            QueryLog.user_id,
            User.email,
            func.count().label("query_count"),
            func.coalesce(func.sum(QueryLog.total_cost_cents), 0).label("total_cost_cents"),
        )
        .join(User, User.id == QueryLog.user_id, isouter=True)
        .group_by(QueryLog.user_id, User.email)
        .order_by(func.sum(QueryLog.total_cost_cents).desc())
        .limit(10)
    )
    if range_start:
        top_query = top_query.where(QueryLog.created_at >= range_start)
    top_result = await db.execute(top_query)
    top_users = [
        {
            "user_id": row.user_id,
            "email": row.email or "—",
            "query_count": int(row.query_count),
            "total_cost_cents": int(row.total_cost_cents),
        }
        for row in top_result.all()
    ]

    return {
        "summary": {
            "total_queries": total_queries,
            "total_cost_cents": total_cost_cents,
            "active_users": active_users,
            "queries_today": queries_today,
        },
        "financials": {
            "free_credits_cents": total_free_credits_cents,
            "signup_credits_cents": signup_credits_cents,
            "referral_credits_cents": referral_credits_cents,
            "revenue_cents": revenue_cents,
            "provider_cost_cents": provider_cost_cents,
        },
        "signups": {
            "total": total_real_users,
            "in_range": signups_in_range,
        },
        "model_breakdown": model_breakdown,
        "provider_breakdown": provider_breakdown,
        "platform_breakdown": platform_breakdown,
        "gateway_breakdown": gateway_breakdown,
        "daily_cost": daily_cost,
        "recent_activity": recent_activity,
        "top_users": top_users,
    }


@router.get("")
async def get_dashboard(
    _admin: User = Depends(require_admin),
    days: Optional[int] = Query(None, ge=1, le=365),
):
    # Serve a recent cached payload if one is fresh — makes range toggles and
    # Refresh clicks feel instant instead of re-running the full aggregation.
    cached = _dash_cache.get(days)
    if cached is not None and (time.monotonic() - cached[0]) < _DASH_CACHE_TTL_SECONDS:
        return cached[1]

    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    range_start = now - timedelta(days=days) if days else None

    # Run the two independent aggregation groups concurrently, each on its own
    # session (an AsyncSession is not safe for concurrent use). model_health
    # runs its heavy percentile SQL in parallel with everything else.
    async def _core():
        async with AsyncSessionLocal() as db:
            return await _core_sections(db, range_start, now, today_start)

    async def _health():
        async with AsyncSessionLocal() as db:
            return await _model_health(db, range_start)

    core, model_health = await asyncio.gather(_core(), _health())

    payload = {"range_days": days, **core, "model_health": model_health}
    _dash_cache[days] = (time.monotonic(), payload)
    return payload

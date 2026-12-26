"""Billing module stub. Full implementation is proprietary (Cloudflare Worker + Stripe integration)."""
from typing import Optional

MIN_TOPUP_CENTS = 500
CREDIT_PACKS = []

def stripe_enabled() -> bool:
    return False

def compute_charge_cents(raw_cost_usd: float, markup: float = 0.0) -> int:
    return max(1, int(raw_cost_usd * 100))

def plan_markup(plan) -> float:
    return 0.0

def get_credit_pack(pack_id: str) -> Optional[dict]:
    return None

def create_credit_checkout(*args, **kwargs):
    raise NotImplementedError("Billing is a proprietary module.")

def create_portal_session(*args, **kwargs):
    raise NotImplementedError("Billing is a proprietary module.")

def construct_webhook_event(payload: bytes, sig_header: str):
    raise NotImplementedError("Billing is a proprietary module.")

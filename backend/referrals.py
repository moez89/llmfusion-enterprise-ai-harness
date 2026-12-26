"""Referral program: reward schedule, code generation, and share copy.

Reward schedule (gross cap $15):
    - the 1st verified referred signup grants $5
    - then every 3 additional signups grants another $5
    - so rewards land at 1, 4, 7 referrals → 3 rewards max ($15 total)

Only verified referred *signups* pay out — that's the one signal we can verify
server-side. WhatsApp shares and Instagram/X follows drive referrals but are not
themselves payable (they cannot be verified and would be trivial to game).
"""

import secrets

# ─── Tunable constants ───────────────────────────────────────────────────────
REFERRAL_REWARD_CENTS = 500          # $5 per reward
REFERRAL_REWARD_CAP_CENTS = 1500     # $15 gross cap
REFERRALS_FOR_FIRST_REWARD = 1       # first signup pays out immediately
REFERRALS_PER_ADDITIONAL_REWARD = 3  # every 3 signups thereafter

# Max number of $5 rewards before hitting the cap (1500 / 500 = 3).
MAX_REWARDS = REFERRAL_REWARD_CAP_CENTS // REFERRAL_REWARD_CENTS

# Code generation alphabet — omits ambiguous chars (0/O, 1/I/L).
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CODE_LENGTH = 8


def rewards_earned(referred_count: int) -> int:
    """Number of $5 rewards a referrer has earned for `referred_count` verified
    signups, capped at MAX_REWARDS.

        0 referrals → 0,  1 → 1,  2-3 → 1,  4 → 2,  7 → 3,  8+ → 3
    """
    if referred_count < REFERRALS_FOR_FIRST_REWARD:
        return 0
    earned = 1 + (referred_count - REFERRALS_FOR_FIRST_REWARD) // REFERRALS_PER_ADDITIONAL_REWARD
    return min(MAX_REWARDS, earned)


def referrals_until_next_reward(referred_count: int) -> int | None:
    """How many more verified signups until the next $5 reward, or None if the
    cap has already been reached."""
    earned = rewards_earned(referred_count)
    if earned >= MAX_REWARDS:
        return None
    next_reward_index = earned + 1  # 1-based
    threshold = REFERRALS_FOR_FIRST_REWARD + (next_reward_index - 1) * REFERRALS_PER_ADDITIONAL_REWARD
    return max(0, threshold - referred_count)


def generate_referral_code() -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH))


def share_messages(link: str) -> list[str]:
    """A small curated set of humanized share templates (already include the link)."""
    return [
        f"I've been using LLM Fusion — it asks GPT, Claude, Gemini & more the same "
        f"question, then has them debate and rank each other's answers. Genuinely useful. "
        f"You get free credit if you sign up here: {link}",
        f"Stop trusting a single AI. LLM Fusion runs your question past a whole panel of "
        f"models and gives you the consensus. Here's a link with free credit to try it: {link}",
        f"Found a neat tool — LLM Fusion gets multiple AIs to peer-review each other before "
        f"answering. Try it (free credit included): {link}",
    ]

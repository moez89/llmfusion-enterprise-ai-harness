"""Google reCAPTCHA Enterprise verification (score-based / v3-style).

Creates an assessment via the reCAPTCHA Enterprise REST API using a restricted
API key. When the feature isn't fully configured (local/dev), verification is a
no-op that returns True so signup keeps working without reCAPTCHA set up.

Provision keys with scripts/setup_recaptcha_enterprise.sh.
"""

import logging

import httpx

from .config import (
    RECAPTCHA_ENTERPRISE_PROJECT_ID,
    RECAPTCHA_ENTERPRISE_API_KEY,
    RECAPTCHA_SITE_KEY,
    RECAPTCHA_MIN_SCORE,
    RECAPTCHA_ACTION,
)

_ENDPOINT = "https://recaptchaenterprise.googleapis.com/v1/projects/{project}/assessments"


def recaptcha_enabled() -> bool:
    """True only when all three pieces are configured."""
    return bool(
        RECAPTCHA_ENTERPRISE_PROJECT_ID
        and RECAPTCHA_ENTERPRISE_API_KEY
        and RECAPTCHA_SITE_KEY
    )


async def verify_recaptcha(token: str | None) -> bool:
    # Not fully configured → feature disabled, allow through (dev/local).
    if not recaptcha_enabled():
        return True
    if not token:
        return False

    url = _ENDPOINT.format(project=RECAPTCHA_ENTERPRISE_PROJECT_ID)
    payload = {
        "event": {
            "token": token,
            "siteKey": RECAPTCHA_SITE_KEY,
            "expectedAction": RECAPTCHA_ACTION,
        }
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url, params={"key": RECAPTCHA_ENTERPRISE_API_KEY}, json=payload
            )
        data = resp.json()
    except Exception:
        logging.getLogger(__name__).exception("reCAPTCHA verification request failed")
        return False

    token_props = data.get("tokenProperties") or {}
    if not token_props.get("valid"):
        return False
    # Action binding: the token must have been minted for our signup action.
    action = token_props.get("action")
    if RECAPTCHA_ACTION and action not in (None, "", RECAPTCHA_ACTION):
        return False
    score = (data.get("riskAnalysis") or {}).get("score")
    if score is None:
        # Checkbox keys carry no score; a valid token is a pass.
        return True
    return float(score) >= RECAPTCHA_MIN_SCORE

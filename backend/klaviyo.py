"""Klaviyo client — sync signups and trigger product-update campaigns.

When KLAVIYO_API_KEY / KLAVIYO_SIGNUPS_LIST_ID are blank the integration is a
no-op so local/dev signup keeps working without the platform configured. All
calls are wrapped so a Klaviyo outage can never break signup.

API reference: https://developers.klaviyo.com/en/reference/api_overview
Revision header pins to a known schema version.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from .config import KLAVIYO_API_KEY, KLAVIYO_SIGNUPS_LIST_ID

log = logging.getLogger(__name__)

_BASE_URL = "https://a.klaviyo.com/api"
_REVISION = "2024-10-15"


def klaviyo_enabled() -> bool:
    return bool(KLAVIYO_API_KEY and KLAVIYO_SIGNUPS_LIST_ID)


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Klaviyo-API-Key {KLAVIYO_API_KEY}",
        "accept": "application/vnd.api+json",
        "content-type": "application/vnd.api+json",
        "revision": _REVISION,
    }


async def subscribe_signup(
    email: str,
    display_name: str | None = None,
    referral_code: str | None = None,
    referred_by_user_id: str | None = None,
) -> None:
    """Upsert a Klaviyo profile for this email and subscribe it to the signups list.

    Fire-and-forget: any failure is logged, never raised. Safe to schedule via
    asyncio.create_task from a request handler.
    """
    if not klaviyo_enabled():
        return

    properties: dict[str, Any] = {}
    if referral_code:
        properties["referral_code"] = referral_code
    if referred_by_user_id:
        properties["referred_by_user_id"] = referred_by_user_id

    attributes: dict[str, Any] = {"email": email}
    if display_name:
        # Klaviyo splits names; we only have a single display field, so put it
        # in first_name where it surfaces in templates as {{ first_name }}.
        attributes["first_name"] = display_name
    if properties:
        attributes["properties"] = properties

    profile_payload = {
        "data": {
            "type": "profile",
            "attributes": attributes,
        }
    }

    subscribe_payload = {
        "data": {
            "type": "profile-subscription-bulk-create-job",
            "attributes": {
                "profiles": {
                    "data": [
                        {
                            "type": "profile",
                            "attributes": {
                                "email": email,
                                "subscriptions": {
                                    "email": {"marketing": {"consent": "SUBSCRIBED"}}
                                },
                            },
                        }
                    ]
                },
            },
            "relationships": {
                "list": {"data": {"type": "list", "id": KLAVIYO_SIGNUPS_LIST_ID}}
            },
        }
    }

    try:
        async with httpx.AsyncClient(timeout=10.0, headers=_headers()) as client:
            # Idempotent upsert: 2xx if new, 409 if email already exists. Either
            # is fine — the subscribe step below is the one that matters.
            resp = await client.post(f"{_BASE_URL}/profiles/", json=profile_payload)
            if resp.status_code not in (200, 201, 202, 409):
                log.warning("Klaviyo profile upsert failed: %s %s", resp.status_code, resp.text)

            resp = await client.post(
                f"{_BASE_URL}/profile-subscription-bulk-create-jobs/",
                json=subscribe_payload,
            )
            if resp.status_code not in (200, 201, 202):
                log.warning(
                    "Klaviyo list subscribe failed: %s %s", resp.status_code, resp.text
                )
    except Exception as e:
        # Never let an ESP outage break signup.
        log.warning("Klaviyo subscribe_signup error for %s: %s", email, e)


async def track_event(
    email: str,
    metric_name: str,
    properties: dict[str, Any] | None = None,
    profile_properties: dict[str, Any] | None = None,
) -> None:
    """Emit a custom Klaviyo event so dashboard-side Flows can trigger off it.

    Klaviyo auto-creates the metric on first use, so no setup is needed for a
    new `metric_name`. Existing flows keyed to that metric will fire on the
    next event.

    `properties` are event-scoped (saved on the event record). Use
    `profile_properties` for marker fields that should land on the profile
    itself — e.g. `{"Verified": True}` so a dashboard-side segment can
    filter members of the signups list by verification status. Klaviyo
    upserts the profile by email as part of the event POST, so this needs
    no extra API call.

    Fire-and-forget like subscribe_signup — never raises, swallow errors.
    """
    if not klaviyo_enabled():
        return

    profile_attributes: dict[str, Any] = {"email": email}
    if profile_properties:
        profile_attributes["properties"] = profile_properties

    payload = {
        "data": {
            "type": "event",
            "attributes": {
                "properties": properties or {},
                "metric": {
                    "data": {
                        "type": "metric",
                        "attributes": {"name": metric_name},
                    }
                },
                "profile": {
                    "data": {
                        "type": "profile",
                        "attributes": profile_attributes,
                    }
                },
            },
        }
    }

    try:
        async with httpx.AsyncClient(timeout=10.0, headers=_headers()) as client:
            resp = await client.post(f"{_BASE_URL}/events/", json=payload)
            if resp.status_code not in (200, 201, 202):
                log.warning(
                    "Klaviyo track_event(%s) failed: %s %s",
                    metric_name, resp.status_code, resp.text,
                )
    except Exception as e:
        log.warning("Klaviyo track_event(%s) error for %s: %s", metric_name, email, e)


async def list_draft_campaigns() -> list[dict[str, Any]]:
    """Return draft email campaigns from Klaviyo as a minimal shape for the admin UI."""
    if not klaviyo_enabled():
        return []

    params = {
        "filter": "and(equals(messages.channel,'email'),equals(status,'Draft'))",
        "sort": "-created_at",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=_headers()) as client:
            resp = await client.get(f"{_BASE_URL}/campaigns/", params=params)
        resp.raise_for_status()
        data = resp.json().get("data", [])
    except Exception as e:
        log.warning("Klaviyo list_draft_campaigns error: %s", e)
        return []

    out: list[dict[str, Any]] = []
    for c in data:
        attrs = c.get("attributes") or {}
        out.append(
            {
                "id": c.get("id"),
                "name": attrs.get("name"),
                "created_at": attrs.get("created_at"),
                "scheduled_at": attrs.get("scheduled_at"),
                "status": attrs.get("status"),
            }
        )
    return out


async def trigger_campaign_send(campaign_id: str) -> tuple[bool, str | None]:
    """Tell Klaviyo to send a previously-drafted campaign. Returns (ok, error_message)."""
    if not klaviyo_enabled():
        return False, "Klaviyo not configured"

    payload = {
        "data": {
            "type": "campaign-send-job",
            "id": campaign_id,
        }
    }
    try:
        async with httpx.AsyncClient(timeout=10.0, headers=_headers()) as client:
            resp = await client.post(f"{_BASE_URL}/campaign-send-jobs/", json=payload)
        if resp.status_code in (200, 201, 202):
            return True, None
        return False, f"{resp.status_code}: {resp.text}"
    except Exception as e:
        return False, str(e)

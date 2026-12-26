"""Minimal Resend-backed transactional email.

We use this for exactly one thing today: when Alex hands a support
conversation off to a human, we email the full transcript to the shared
support inbox. Failures are logged but do not break the request — the
ticket is already in Postgres regardless.
"""

import html
import logging
import os
from typing import Iterable

import httpx

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


async def send_handoff_email(
    *,
    ticket_id: str,
    ticket_title: str,
    ticket_category: str,
    ticket_priority: str,
    requesting_user_email: str,
    requesting_user_id: str,
    transcript: list[dict],
) -> bool:
    """Send the handoff notification. Returns True on success, False otherwise.

    `transcript` is the persisted ticket transcript (list of
    `{role, content, attachments?}`). Attachments are referenced by name
    in the body (we do not re-attach the raw image bytes here — admins
    can open the ticket in the dashboard to inspect them).
    """
    api_key = _env("RESEND_API_KEY")
    support_address = _env("SUPPORT_EMAIL_ADDRESS", "support@llmfusion.app")
    # From must be on a Resend-verified domain (see send_verification_email); the
    # support inbox stays the To/reply-to so the transcript lands with a human.
    from_address = _env("EMAIL_FROM_ADDRESS") or support_address
    if not api_key:
        logger.warning("RESEND_API_KEY not set — skipping handoff email for ticket %s", ticket_id)
        return False

    subject = f"[Support] {ticket_title or 'New handoff'} ({ticket_id})"
    text_body, html_body = _render_bodies(
        ticket_id=ticket_id,
        ticket_title=ticket_title,
        ticket_category=ticket_category,
        ticket_priority=ticket_priority,
        requesting_user_email=requesting_user_email,
        requesting_user_id=requesting_user_id,
        transcript=transcript,
    )

    payload = {
        "from": from_address,
        "to": [support_address],
        "reply_to": requesting_user_email or support_address,
        "subject": subject,
        "text": text_body,
        "html": html_body,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(RESEND_API_URL, json=payload, headers=headers)
            res.raise_for_status()
            return True
    except Exception as exc:  # pragma: no cover — best-effort
        logger.exception("Failed to send handoff email for ticket %s: %s", ticket_id, exc)
        return False


async def send_verification_email(
    *,
    to_email: str,
    verify_url: str,
    display_name: str | None,
) -> bool:
    """Send the email-verification link to a new signup. Returns True on success.

    Best-effort: if RESEND_API_KEY isn't configured we log and return False so
    callers (signup, resend endpoint) can still complete the user-facing flow
    without exposing an internal error.
    """
    api_key = _env("RESEND_API_KEY")
    # From must be on a Resend-verified domain or the send is rejected with a 403
    # (no email, nothing in the dashboard). EMAIL_FROM_ADDRESS lets us point at a
    # verified sender independently of the support inbox; falls back to it.
    from_address = _env("EMAIL_FROM_ADDRESS") or _env("SUPPORT_EMAIL_ADDRESS", "support@llmfusion.app")
    if not api_key:
        logger.warning("RESEND_API_KEY not set — skipping verification email for %s", to_email)
        return False

    greeting = f"Hi {display_name}," if display_name else "Welcome to LLM Fusion,"
    safe_url = html.escape(verify_url, quote=True)
    safe_greeting = html.escape(greeting)

    text_body = (
        f"{greeting}\n\n"
        "Please confirm your email address to finish setting up your LLM Fusion account.\n\n"
        f"{verify_url}\n\n"
        "This link expires in 24 hours. If you didn't sign up, you can ignore this email.\n"
    )
    html_body = f"""<!doctype html>
<html><body style='font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#222;max-width:560px;margin:0 auto;padding:32px 24px'>
  <h2 style='margin:0 0 16px'>Confirm your email</h2>
  <p style='margin:0 0 16px;color:#444'>{safe_greeting}</p>
  <p style='margin:0 0 24px;color:#444'>Please confirm your email address to finish setting up your LLM Fusion account.</p>
  <p style='margin:0 0 24px'>
    <a href='{safe_url}' style='display:inline-block;background:#4a90e2;color:#fff;text-decoration:none;padding:12px 20px;border-radius:6px;font-weight:600'>Confirm email</a>
  </p>
  <p style='margin:0 0 8px;color:#666;font-size:13px'>Or paste this link into your browser:</p>
  <p style='margin:0 0 24px;color:#4a90e2;font-size:13px;word-break:break-all'>{safe_url}</p>
  <p style='margin:24px 0 0;color:#888;font-size:12px'>This link expires in 24 hours. If you didn't sign up, you can ignore this email.</p>
</body></html>"""

    payload = {
        "from": from_address,
        "to": [to_email],
        "subject": "Confirm your LLM Fusion email",
        "text": text_body,
        "html": html_body,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(RESEND_API_URL, json=payload, headers=headers)
            res.raise_for_status()
            return True
    except Exception as exc:  # pragma: no cover — best-effort
        logger.exception("Failed to send verification email to %s: %s", to_email, exc)
        return False


def _render_bodies(
    *,
    ticket_id: str,
    ticket_title: str,
    ticket_category: str,
    ticket_priority: str,
    requesting_user_email: str,
    requesting_user_id: str,
    transcript: list[dict],
) -> tuple[str, str]:
    header_lines = [
        f"Ticket: {ticket_id}",
        f"Title: {ticket_title}",
        f"Category: {ticket_category}",
        f"Priority: {ticket_priority}",
        f"From: {requesting_user_email} (user_id={requesting_user_id})",
        "",
        "Transcript:",
        "",
    ]
    text_parts: list[str] = list(header_lines)
    for entry in transcript or []:
        role = entry.get("role", "user")
        speaker = "User" if role == "user" else "Alex"
        text_parts.append(f"--- {speaker} ---")
        text_parts.append(entry.get("content", "") or "")
        attachments = entry.get("attachments") or []
        if attachments:
            text_parts.append(f"({len(attachments)} attachment(s))")
        text_parts.append("")

    text_body = "\n".join(text_parts)

    html_transcript_parts: list[str] = []
    for entry in transcript or []:
        role = entry.get("role", "user")
        speaker = "User" if role == "user" else "Alex"
        content_html = html.escape(entry.get("content", "") or "").replace("\n", "<br>")
        attachments = entry.get("attachments") or []
        attach_html = (
            f"<div style='color:#888;font-size:12px'>({len(attachments)} attachment(s))</div>"
            if attachments else ""
        )
        bg = "#f5f7fa" if role == "user" else "#fff7ed"
        html_transcript_parts.append(
            f"<div style='margin:8px 0;padding:10px 12px;background:{bg};"
            f"border-radius:8px'><b>{speaker}</b><br>{content_html}{attach_html}</div>"
        )

    html_body = f"""<!doctype html>
<html><body style='font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#222;max-width:680px;margin:0 auto;padding:24px'>
  <h2 style='margin:0 0 8px'>Support handoff — {html.escape(ticket_title)}</h2>
  <p style='margin:0 0 16px;color:#555'>
    <b>Ticket:</b> <code>{html.escape(ticket_id)}</code><br>
    <b>From:</b> {html.escape(requesting_user_email)} <span style='color:#999'>(user_id={html.escape(requesting_user_id)})</span><br>
    <b>Category:</b> {html.escape(ticket_category)} · <b>Priority:</b> {html.escape(ticket_priority)}
  </p>
  <h3 style='margin:16px 0 8px'>Transcript</h3>
  {''.join(html_transcript_parts)}
  <p style='margin-top:24px;color:#888;font-size:12px'>
    Auto-generated by LLM Fusion when Alex escalated this conversation.
  </p>
</body></html>"""
    return text_body, html_body

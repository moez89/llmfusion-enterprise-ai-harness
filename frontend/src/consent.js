/**
 * Analytics consent (WP-7).
 *
 * The published privacy policy promises consent-before-analytics and respect
 * for the Do Not Track / Global Privacy Control signals. This module is the
 * single source of truth for that decision; `main.jsx` gates the PostHog
 * initialization on it.
 *
 * Error monitoring (Sentry) is deliberately NOT gated here: it is operational
 * telemetry processed under legitimate interest, with masked, error-only
 * replays and no personal data attached (see AuthContext.identifyPayload).
 */

export const CONSENT_KEY = 'analytics_consent_v1';
export const CONSENT_EVENT = 'analytics-consent-changed';

/** @returns {'granted'|'denied'|null} — null when the user hasn't chosen yet. */
export function getConsent() {
  try {
    const v = localStorage.getItem(CONSENT_KEY);
    return v === 'granted' || v === 'denied' ? v : null;
  } catch {
    return null; // localStorage can throw (private mode, blocked cookies)
  }
}

/** Persist the choice and notify listeners (main.jsx initializes PostHog on grant). */
export function setConsent(value) {
  if (value !== 'granted' && value !== 'denied') return;
  try {
    localStorage.setItem(CONSENT_KEY, value);
  } catch {
    /* best-effort: the in-memory event still applies for this page view */
  }
  try {
    window.dispatchEvent(new CustomEvent(CONSENT_EVENT, { detail: value }));
  } catch {
    /* no window (SSR/tests) — nothing to notify */
  }
}

/** True when the browser signals Do Not Track or Global Privacy Control. */
export function dntActive() {
  try {
    const nav = typeof navigator !== 'undefined' ? navigator : undefined;
    const win = typeof window !== 'undefined' ? window : undefined;
    if (nav?.doNotTrack === '1') return true;
    if (win?.doNotTrack === '1') return true;
    if (nav?.globalPrivacyControl === true) return true;
    return false;
  } catch {
    return false;
  }
}

/**
 * Telemetry identity: id-only. Neither Sentry nor PostHog ever receives an
 * email address or display name (WP-7 / privacy policy §5.1).
 */
export function identifyPayload(u) {
  return u ? { id: u.id } : null;
}

/** True when analytics may run right now: explicit consent and no DNT signal. */
export function analyticsAllowed() {
  return !dntActive() && getConsent() === 'granted';
}

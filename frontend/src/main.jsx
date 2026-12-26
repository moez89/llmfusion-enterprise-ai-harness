import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import * as Sentry from '@sentry/react'
import posthog from 'posthog-js'
import './index.css'
import App from './App.jsx'
import { initWebVitals } from './webVitals'
import { CONSENT_EVENT, analyticsAllowed } from './consent'

// Telemetry split (WP-7): product analytics (PostHog) is consent-gated and
// honours DNT/GPC; error monitoring (Sentry) runs under legitimate interest
// with masked, error-only replays and an id-only user.

// Sentry — error & performance tracking. No-op if DSN is unset.
const SENTRY_DSN = import.meta.env.VITE_SENTRY_DSN
if (SENTRY_DSN) {
  Sentry.init({
    dsn: SENTRY_DSN,
    environment: import.meta.env.MODE,
    integrations: [Sentry.browserTracingIntegration(), Sentry.replayIntegration({
      maskAllText: true,       // privacy: don't capture text content
      blockAllMedia: true,     // privacy: don't capture media
    })],
    tracesSampleRate: 0.1,
    replaysSessionSampleRate: 0.0,   // off by default
    replaysOnErrorSampleRate: 1.0,   // record replay only when an error occurs
  })
}

// PostHog — product analytics (page views, events, funnels). No-op unless a key
// is configured AND the visitor granted consent AND no DNT/GPC signal is set.
const POSTHOG_KEY = import.meta.env.VITE_POSTHOG_KEY

export function initPostHog() {
  if (!POSTHOG_KEY) return false
  if (posthog.__loaded) return true // idempotent: startup or consent event
  if (!analyticsAllowed()) return false
  posthog.init(POSTHOG_KEY, {
    api_host: import.meta.env.VITE_POSTHOG_HOST || 'https://us.i.posthog.com',
    capture_pageview: true,
    capture_pageleave: true,
    autocapture: true,
    persistence: 'localStorage+cookie',
    // privacy: mask inputs so we never record what users type
    session_recording: { maskAllInputs: true, maskTextSelector: '*' },
  })
  // Report real-user Core Web Vitals once PostHog is live.
  initWebVitals()
  return true
}

initPostHog()
// Consent granted later in the session (banner Accept) starts analytics then.
window.addEventListener(CONSENT_EVENT, () => { initPostHog() })

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

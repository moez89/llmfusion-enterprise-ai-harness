/**
 * Core Web Vitals → PostHog (Real User Monitoring).
 *
 * Reports field LCP / INP / CLS / TTFB / FCP as `web_vitals` events so we can
 * track real-user front-end performance (and regressions) over time, alongside
 * the lab numbers from the Lighthouse harness in /bench. Best-effort: a no-op if
 * PostHog isn't initialized.
 */

import posthog from 'posthog-js';
import { onCLS, onINP, onLCP, onTTFB, onFCP } from 'web-vitals';

function report(metric) {
  try {
    // Only report when PostHog actually initialized (i.e. analytics consent
    // was granted and no DNT/GPC signal is present).
    if (!posthog.__loaded) return;
    posthog.capture('web_vitals', {
      metric_name: metric.name,        // LCP | INP | CLS | TTFB | FCP
      metric_value: metric.value,
      metric_rating: metric.rating,    // good | needs-improvement | poor
      metric_delta: metric.delta,
      metric_id: metric.id,
      navigation_type: metric.navigationType,
      path: window.location.pathname,
    });
  } catch {
    /* analytics is best-effort — never let it break the app */
  }
}

export function initWebVitals() {
  onCLS(report);
  onINP(report);
  onLCP(report);
  onTTFB(report);
  onFCP(report);
}

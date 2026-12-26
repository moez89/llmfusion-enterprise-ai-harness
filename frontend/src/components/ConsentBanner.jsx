import { useState } from 'react';
import { getConsent, setConsent, dntActive } from '../consent';
import './ConsentBanner.css';

/**
 * First-visit analytics consent bar (WP-7). Shown only when an analytics key is
 * configured, the visitor hasn't chosen yet, and no DNT/GPC signal is set —
 * a DNT browser is treated as a decline, so we never ask.
 */
export default function ConsentBanner() {
  const hasKey = !!import.meta.env.VITE_POSTHOG_KEY;
  const [choice, setChoice] = useState(() => getConsent());

  if (!hasKey || choice !== null || dntActive()) return null;

  const choose = (value) => {
    setConsent(value);        // persists + fires the event main.jsx listens for
    setChoice(value);
  };

  return (
    <div className="consent-banner" role="region" aria-label="Analytics consent">
      <span className="consent-banner-text">
        We’d like to use privacy-friendly analytics to improve the product. No
        ads, no data brokers — and you can decline without losing any features.
      </span>
      <button data-testid="consent-accept" className="consent-banner-accept" onClick={() => choose('granted')}>
        Accept
      </button>
      <button data-testid="consent-decline" className="consent-banner-decline" onClick={() => choose('denied')}>
        Decline
      </button>
    </div>
  );
}

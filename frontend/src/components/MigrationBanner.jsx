import { useState } from 'react';
import './MigrationBanner.css';

const DISMISSED_KEY = 'llm-fusion:migration-banner-dismissed';

export default function MigrationBanner() {
  const [dismissed, setDismissed] = useState(() => {
    try { return localStorage.getItem(DISMISSED_KEY) === '1'; } catch { return false; }
  });

  if (dismissed) return null;

  const dismiss = () => {
    setDismissed(true);
    try { localStorage.setItem(DISMISSED_KEY, '1'); } catch { /* noop */ }
  };

  return (
    <div className="migration-banner" role="status">
      <span className="migration-banner-icon" aria-hidden="true">&#x1F680;</span>
      <span className="migration-banner-text">
        <strong>We're becoming LLM Fusion!</strong>{' '}
        Services may be briefly interrupted as we migrate to{' '}
        <a href="https://llmfusion.app" className="migration-banner-link">llmfusion.app</a>.
        Thank you for your patience — something great is on the way.
      </span>
      <button
        data-testid="migration-banner-dismiss"
        className="migration-banner-close"
        onClick={dismiss}
        aria-label="Dismiss"
      >
        &#x2715;
      </button>
    </div>
  );
}

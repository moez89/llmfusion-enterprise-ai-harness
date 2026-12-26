import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import './MfaBanner.css';

const MFA_DISMISSED_KEY = 'lc_mfa_banner_dismissed';

export default function MfaBanner({ mfaEnabled }) {
  const navigate = useNavigate();
  const [dismissed, setDismissed] = useState(() => {
    try { return localStorage.getItem(MFA_DISMISSED_KEY) === '1'; } catch { return false; }
  });

  if (mfaEnabled || dismissed) return null;

  const dismiss = () => {
    setDismissed(true);
    try { localStorage.setItem(MFA_DISMISSED_KEY, '1'); } catch { /* noop */ }
  };

  return (
    <div className="mfa-banner">
      <span className="mfa-banner-text">
        Protect your account and payment methods with two-factor authentication.
      </span>
      <button data-testid="mfa-banner-setup" className="mfa-banner-action" onClick={() => navigate('/app/settings')}>
        Set up now
      </button>
      <button data-testid="mfa-banner-dismiss" className="mfa-banner-close" onClick={dismiss} aria-label="Dismiss">
        &#x2715;
      </button>
    </div>
  );
}

import { useState } from 'react';
import { api } from '../../api';
import './OAuthButtons.css';

const REF_STORAGE_KEY = 'lc_ref';

function GoogleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24">
      <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" fill="#4285F4"/>
      <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
      <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
      <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
    </svg>
  );
}

function GitHubIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 1.27a11 11 0 00-3.48 21.46c.55.1.75-.24.75-.53v-1.85c-3.07.67-3.72-1.48-3.72-1.48a2.93 2.93 0 00-1.23-1.61c-1-.69.08-.67.08-.67a2.32 2.32 0 011.7 1.14 2.36 2.36 0 003.22.92 2.36 2.36 0 01.7-1.48c-2.45-.28-5.02-1.23-5.02-5.47a4.28 4.28 0 011.14-2.97 3.98 3.98 0 01.11-2.93s.93-.3 3.04 1.13a10.5 10.5 0 015.54 0c2.11-1.43 3.04-1.13 3.04-1.13a3.98 3.98 0 01.11 2.93 4.28 4.28 0 011.14 2.97c0 4.26-2.58 5.19-5.04 5.47a2.64 2.64 0 01.75 2.05v3.04c0 .29.2.64.76.53A11 11 0 0012 1.27z"/>
    </svg>
  );
}

export default function OAuthButtons({ label = 'Sign in' }) {
  const [loading, setLoading] = useState(null);
  const [error, setError] = useState('');

  const handleOAuth = async (provider) => {
    setLoading(provider);
    setError('');
    try {
      let referralCode = null;
      try { referralCode = localStorage.getItem(REF_STORAGE_KEY); } catch { /* noop */ }
      const { url } = await api.oauthAuthorize(provider, referralCode);
      window.location.href = url;
    } catch (err) {
      setError(err.message || 'Could not start OAuth flow');
      setLoading(null);
    }
  };

  return (
    <div className="oauth-section">
      {error && <div className="auth-error">{error}</div>}
      <div className="oauth-buttons">
        <button
          data-testid="auth-oauth-google"
          className="oauth-btn oauth-google"
          onClick={() => handleOAuth('google')}
          disabled={!!loading}
          type="button"
        >
          <GoogleIcon />
          {loading === 'google' ? 'Redirecting…' : `${label} with Google`}
        </button>
        <button
          data-testid="auth-oauth-github"
          className="oauth-btn oauth-github"
          onClick={() => handleOAuth('github')}
          disabled={!!loading}
          type="button"
        >
          <GitHubIcon />
          {loading === 'github' ? 'Redirecting…' : `${label} with GitHub`}
        </button>
      </div>
      <div className="oauth-divider">
        <span>or</span>
      </div>
    </div>
  );
}

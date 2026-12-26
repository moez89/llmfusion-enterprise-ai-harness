import { useState, useEffect } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import AuthLayout from '../components/auth/AuthLayout';
import OAuthButtons from '../components/auth/OAuthButtons';
import { useAuth } from '../contexts/AuthContext';
import { userFacingError } from '../api';

const RECAPTCHA_SITE_KEY = import.meta.env.VITE_RECAPTCHA_SITE_KEY || '';
const REF_STORAGE_KEY = 'lc_ref';

// Inject the reCAPTCHA Enterprise script once (no-op when no site key is configured).
function loadRecaptcha() {
  if (!RECAPTCHA_SITE_KEY) return;
  if (document.querySelector('script[data-recaptcha]')) return;
  const s = document.createElement('script');
  s.src = `https://www.google.com/recaptcha/enterprise.js?render=${RECAPTCHA_SITE_KEY}`;
  s.async = true;
  s.defer = true;
  s.setAttribute('data-recaptcha', 'true');
  document.head.appendChild(s);
}

// Resolve an Enterprise score token, or null when reCAPTCHA isn't configured/available.
function getRecaptchaToken() {
  const grecaptcha = window.grecaptcha?.enterprise;
  if (!RECAPTCHA_SITE_KEY || !grecaptcha) return Promise.resolve(null);
  return new Promise((resolve) => {
    grecaptcha.ready(() => {
      grecaptcha
        .execute(RECAPTCHA_SITE_KEY, { action: 'signup' })
        .then(resolve)
        .catch(() => resolve(null));
    });
  });
}

export default function SignupPage() {
  const { signup } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  // Capture ?ref=CODE so the referrer gets credited, surviving navigation.
  useEffect(() => {
    const ref = searchParams.get('ref');
    if (ref) {
      try { localStorage.setItem(REF_STORAGE_KEY, ref); } catch { /* noop */ }
    }
    loadRecaptcha();
  }, [searchParams]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (password.length < 8) { setError('Password must be at least 8 characters'); return; }
    setLoading(true);
    try {
      const recaptchaToken = await getRecaptchaToken();
      let referralCode = searchParams.get('ref');
      if (!referralCode) {
        try { referralCode = localStorage.getItem(REF_STORAGE_KEY); } catch { /* noop */ }
      }
      const res = await signup(email, password, displayName || undefined, { recaptchaToken, referralCode: referralCode || undefined });
      try { localStorage.removeItem(REF_STORAGE_KEY); } catch { /* noop */ }
      // The backend returns { verification_pending: true, email } — route to
      // the "check your email" screen instead of /app/chat.
      const target = res?.email || email;
      navigate(`/verify-email-sent?email=${encodeURIComponent(target)}`);
    } catch (err) {
      setError(userFacingError(err, 'Signup failed'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout title="Create your account" subtitle="Start deliberating with AI councils">
      <OAuthButtons label="Sign up" />
      <form className="auth-form" onSubmit={handleSubmit}>
        {error && <div className="auth-error">{error}</div>}
        <div className="auth-field">
          <label>Name (optional)</label>
          <input data-testid="signup-name-input" type="text" value={displayName} onChange={e => setDisplayName(e.target.value)} placeholder="Your name" />
        </div>
        <div className="auth-field">
          <label>Email</label>
          <input data-testid="signup-email-input" type="email" value={email} onChange={e => setEmail(e.target.value)} required />
        </div>
        <div className="auth-field">
          <label>Password</label>
          <input data-testid="signup-password-input" type="password" value={password} onChange={e => setPassword(e.target.value)} required minLength={8} placeholder="Min. 8 characters" />
        </div>
        <button data-testid="signup-submit" className="auth-btn" type="submit" disabled={loading}>
          {loading ? 'Creating account…' : 'Create account'}
        </button>
      </form>
      {RECAPTCHA_SITE_KEY && (
        <div className="auth-recaptcha-notice">
          This site is protected by reCAPTCHA and the Google{' '}
          <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">Privacy Policy</a> and{' '}
          <a href="https://policies.google.com/terms" target="_blank" rel="noreferrer">Terms of Service</a> apply.
        </div>
      )}
      <div className="auth-footer">
        Already have an account? <Link data-testid="signup-login-link" to="/login">Sign in</Link>
      </div>
    </AuthLayout>
  );
}

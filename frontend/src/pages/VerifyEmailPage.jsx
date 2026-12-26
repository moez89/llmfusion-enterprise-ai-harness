import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import AuthLayout from '../components/auth/AuthLayout';
import { useAuth } from '../contexts/AuthContext';
import { api, ApiError } from '../api';

export default function VerifyEmailPage() {
  const { verifyEmail } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';
  // Skip the 'verifying' phase entirely when the URL has no token — go
  // straight to the error state so the resend form renders on first paint
  // (also keeps the lint rule against setState-in-effect happy).
  const [status, setStatus] = useState(() => (token ? 'verifying' : 'error'));
  const [errorMsg, setErrorMsg] = useState(() =>
    token ? '' : 'This link is missing a verification token.'
  );

  // Resend form (shown only on error).
  const [resendEmail, setResendEmail] = useState('');
  const [resendState, setResendState] = useState('idle'); // 'idle' | 'sending' | 'sent'

  // React StrictMode double-invokes effects in dev, which would burn the
  // (single-use) verification flow twice. Idempotent on the server, but
  // we still don't want two redirects fighting each other.
  const fired = useRef(false);

  useEffect(() => {
    if (fired.current) return;
    fired.current = true;
    if (!token) return;
    (async () => {
      try {
        await verifyEmail(token);
        setStatus('success');
        setTimeout(() => navigate('/app/chat'), 1200);
      } catch (err) {
        setStatus('error');
        if (err instanceof ApiError && err.code === 'invalid_or_expired_token') {
          setErrorMsg('This verification link is invalid or has expired.');
        } else {
          setErrorMsg(err?.message || 'Verification failed. Please try again.');
        }
      }
    })();
  }, [token, verifyEmail, navigate]);

  const handleResend = async (e) => {
    e.preventDefault();
    if (!resendEmail) return;
    setResendState('sending');
    try {
      await api.resendVerificationEmail(resendEmail);
    } catch {
      // Generic endpoint — always show "sent".
    }
    setResendState('sent');
  };

  if (status === 'verifying') {
    return (
      <AuthLayout title="Verifying your email" subtitle="Just a moment…">
        <div style={{ textAlign: 'center', color: '#666', padding: '16px 0' }}>
          Confirming your email address…
        </div>
      </AuthLayout>
    );
  }

  if (status === 'success') {
    return (
      <AuthLayout title="Email verified" subtitle="Welcome to LLM Fusion">
        <div style={{
          background: '#eaf6ea', color: '#1f5a1f', padding: '12px 14px',
          borderRadius: 6, fontSize: 14, textAlign: 'center',
        }}>
          Your email is confirmed. Taking you to the app…
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Verification failed" subtitle="This link can't be used">
      <div className="auth-form">
        <div className="auth-error">{errorMsg}</div>
        <p style={{ margin: '0 0 12px', color: '#666', fontSize: 13 }}>
          Verification links expire after 24 hours. Enter your email below to get a new one.
        </p>
        {resendState === 'sent' ? (
          <div style={{
            background: '#eaf6ea', color: '#1f5a1f', padding: '10px 12px',
            borderRadius: 6, fontSize: 14,
          }}>
            If an account with that email exists, a new verification link is on its way.
          </div>
        ) : (
          <form className="auth-form" onSubmit={handleResend}>
            <div className="auth-field">
              <label>Email</label>
              <input
                data-testid="verify-email-resend-input"
                type="email"
                value={resendEmail}
                onChange={e => setResendEmail(e.target.value)}
                required
                autoFocus
              />
            </div>
            <button data-testid="verify-email-resend-submit" type="submit" className="auth-btn" disabled={resendState === 'sending'}>
              {resendState === 'sending' ? 'Sending…' : 'Send a new link'}
            </button>
          </form>
        )}
      </div>
      <div className="auth-footer">
        <Link data-testid="verify-email-login-link" to="/login">Back to sign in</Link>
      </div>
    </AuthLayout>
  );
}

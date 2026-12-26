import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import AuthLayout from '../components/auth/AuthLayout';
import OAuthButtons from '../components/auth/OAuthButtons';
import { useAuth } from '../contexts/AuthContext';
import { api, ApiError, userFacingError } from '../api';

export default function LoginPage() {
  const { login, mfaLogin } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  // Set when login returns 403 { code: 'email_not_verified' } so the form
  // can render the resend-verification CTA inline instead of a generic error.
  const [needsVerification, setNeedsVerification] = useState(null);
  const [resendState, setResendState] = useState('idle'); // 'idle' | 'sending' | 'sent'

  const [mfaToken, setMfaToken] = useState(null);
  const [mfaCode, setMfaCode] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setNeedsVerification(null);
    setResendState('idle');
    setLoading(true);
    try {
      const res = await login(email, password);
      if (res.mfa_required) {
        setMfaToken(res.mfa_token);
      } else {
        navigate('/app/chat');
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === 'email_not_verified') {
        setNeedsVerification(err.detail?.email || email);
      } else {
        setError(userFacingError(err, 'Login failed'));
      }
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    if (!needsVerification) return;
    setResendState('sending');
    try {
      await api.resendVerificationEmail(needsVerification);
    } catch {
      // Endpoint is intentionally generic — swallow and still show "sent".
    }
    setResendState('sent');
  };

  const handleMfaSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await mfaLogin(mfaToken, mfaCode);
      navigate('/app/chat');
    } catch (err) {
      setError(userFacingError(err, 'Invalid code'));
    } finally {
      setLoading(false);
    }
  };

  if (mfaToken) {
    return (
      <AuthLayout title="Two-factor authentication" subtitle="Enter the code from your authenticator app">
        <form className="auth-form" onSubmit={handleMfaSubmit}>
          {error && <div className="auth-error">{error}</div>}
          <div className="auth-field">
            <label>Authentication code</label>
            <input
              data-testid="login-mfa-code-input"
              type="text"
              value={mfaCode}
              onChange={e => setMfaCode(e.target.value)}
              required
              autoFocus
              maxLength={9}
              placeholder="000000 or backup code"
              autoComplete="one-time-code"
            />
          </div>
          <button data-testid="login-mfa-verify" className="auth-btn" type="submit" disabled={loading}>
            {loading ? 'Verifying…' : 'Verify'}
          </button>
        </form>
        <div className="auth-footer">
          <button
            data-testid="login-mfa-back"
            className="auth-link-btn"
            onClick={() => { setMfaToken(null); setMfaCode(''); setError(''); }}
          >
            Back to login
          </button>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Welcome back" subtitle="Sign in to your LLM Fusion account">
      <OAuthButtons label="Sign in" />
      <form className="auth-form" onSubmit={handleSubmit}>
        {error && <div className="auth-error">{error}</div>}
        {needsVerification && (
          <div className="auth-error" style={{ background: '#fff7e6', color: '#7a4a00', borderColor: '#f0c97a' }}>
            <div style={{ marginBottom: 8 }}>
              We recently added email verification. Please confirm <b>{needsVerification}</b> to continue — click below to receive a one-time link.
            </div>
            {resendState === 'sent' ? (
              <div style={{ fontSize: 13 }}>Verification email sent — check your inbox.</div>
            ) : (
              <button
                data-testid="login-resend-verification"
                type="button"
                className="auth-link-btn"
                onClick={handleResend}
                disabled={resendState === 'sending'}
              >
                {resendState === 'sending' ? 'Sending…' : 'Resend verification email'}
              </button>
            )}
          </div>
        )}
        <div className="auth-field">
          <label>Email</label>
          <input data-testid="login-email-input" type="email" value={email} onChange={e => setEmail(e.target.value)} required autoFocus />
        </div>
        <div className="auth-field">
          <label>Password</label>
          <input data-testid="login-password-input" type="password" value={password} onChange={e => setPassword(e.target.value)} required />
        </div>
        <button data-testid="login-submit" className="auth-btn" type="submit" disabled={loading}>
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
      <div className="auth-footer">
        Don&apos;t have an account? <Link data-testid="login-signup-link" to="/signup">Sign up</Link>
      </div>
    </AuthLayout>
  );
}

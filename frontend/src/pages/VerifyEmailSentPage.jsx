import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import AuthLayout from '../components/auth/AuthLayout';
import { api } from '../api';

export default function VerifyEmailSentPage() {
  const [searchParams] = useSearchParams();
  const email = searchParams.get('email') || '';
  const [state, setState] = useState('idle'); // 'idle' | 'sending' | 'sent'
  const [error, setError] = useState('');

  const handleResend = async () => {
    if (!email) { setError('Missing email — please sign up again.'); return; }
    setError('');
    setState('sending');
    try {
      await api.resendVerificationEmail(email);
    } catch {
      // Endpoint is intentionally generic; surface the success state regardless.
    }
    setState('sent');
  };

  return (
    <AuthLayout title="Check your inbox" subtitle="One last step before you're in">
      <div className="auth-form">
        <p style={{ margin: '0 0 16px', color: '#444', lineHeight: 1.5 }}>
          We sent a verification link to{' '}
          <b style={{ color: '#222' }}>{email || 'your email address'}</b>.
          Click the link to confirm your email and finish setting up your account.
        </p>
        <p style={{ margin: '0 0 24px', color: '#666', fontSize: 13 }}>
          The link expires in 24 hours. Didn't get it? Check spam, or resend below.
        </p>
        {error && <div className="auth-error">{error}</div>}
        {state === 'sent' ? (
          <div style={{
            background: '#eaf6ea', color: '#1f5a1f', padding: '10px 12px',
            borderRadius: 6, fontSize: 14, marginBottom: 16,
          }}>
            Verification email sent. Please check your inbox.
          </div>
        ) : (
          <button
            data-testid="verify-email-sent-resend"
            type="button"
            className="auth-btn"
            onClick={handleResend}
            disabled={state === 'sending' || !email}
          >
            {state === 'sending' ? 'Sending…' : 'Resend verification email'}
          </button>
        )}
      </div>
      <div className="auth-footer">
        Already verified? <Link data-testid="verify-email-sent-login-link" to="/login">Sign in</Link>
      </div>
    </AuthLayout>
  );
}

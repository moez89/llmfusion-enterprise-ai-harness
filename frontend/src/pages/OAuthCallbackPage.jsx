import { useEffect, useState, useRef } from 'react';
import { useParams, useSearchParams, useNavigate, Link } from 'react-router-dom';
import AuthLayout from '../components/auth/AuthLayout';
import { useAuth } from '../contexts/AuthContext';
import { userFacingError } from '../api';

export default function OAuthCallbackPage() {
  const { provider } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { oauthCallback } = useAuth();
  const [error, setError] = useState('');
  const exchanged = useRef(false);

  useEffect(() => {
    if (exchanged.current) return;
    exchanged.current = true;

    const code = searchParams.get('code');
    const state = searchParams.get('state');

    if (!code || !state) {
      setError('Missing authorization code. Please try again.');
      return;
    }

    (async () => {
      try {
        const res = await oauthCallback(provider, code, state);
        if (res.mfa_required) {
          navigate('/login', { state: { mfaToken: res.mfa_token, mfaRequired: true } });
        } else {
          navigate('/app/chat', { replace: true });
        }
      } catch (err) {
        setError(userFacingError(err, 'Authentication failed. Please try again.'));
      }
    })();
  }, [provider, searchParams, navigate, oauthCallback]);

  if (error) {
    return (
      <AuthLayout title="Authentication failed" subtitle={error}>
        <div className="auth-footer">
          <Link data-testid="oauth-callback-login-link" to="/login">Back to sign in</Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Signing you in" subtitle="Please wait...">
      <div style={{ textAlign: 'center', padding: '20px 0', color: 'var(--mid-gray)', fontSize: 14 }}>
        Completing authentication...
      </div>
    </AuthLayout>
  );
}

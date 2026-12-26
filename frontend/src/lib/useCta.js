import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router-dom';

/**
 * Marketing CTAs need to know whether the visitor is signed in.
 *   - logged out → /signup with the caller's ref tag
 *   - logged in  → land them somewhere useful in the app
 *
 * `user === undefined` means auth is still loading; we route to signup as the
 * conservative fallback (matches the previous behaviour).
 */
const APP_TARGETS = {
  assemble: '/app/councils/new',
  query:    '/app/chat',
  apikey:   '/app/settings',
  billing:  '/app/billing',
};

export function useCta() {
  const { user } = useAuth();
  const navigate = useNavigate();

  return (intent, refName) => {
    if (user) {
      navigate(APP_TARGETS[intent] || '/app/chat');
    } else {
      navigate(refName ? `/signup?ref=${refName}` : '/signup');
    }
  };
}

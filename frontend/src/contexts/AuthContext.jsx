import { createContext, useContext, useState, useEffect, useRef, useCallback } from 'react';
import * as Sentry from '@sentry/react';
import posthog from 'posthog-js';
import { api, ApiError, tryRefresh, SESSION_EXPIRED_EVENT } from '../api';
import { identifyPayload } from '../consent';

const AuthContext = createContext(null);

const REFRESH_INTERVAL_MS = 12 * 60 * 1000; // 12 minutes (80% of 15-min access token lifetime)

// Identify the user to Sentry + PostHog (no-ops if those SDKs weren't init'd).
function identifyUser(u) {
  if (u) {
    Sentry.setUser(identifyPayload(u));
    if (posthog.__loaded) posthog.identify(u.id);
  } else {
    Sentry.setUser(null);
    if (posthog.__loaded) posthog.reset();
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined); // undefined = loading, null = not logged in
  const [loading, setLoading] = useState(true);
  const refreshTimer = useRef(null);

  const startRefreshTimer = useCallback(() => {
    if (refreshTimer.current) clearInterval(refreshTimer.current);
    refreshTimer.current = setInterval(() => {
      tryRefresh();
    }, REFRESH_INTERVAL_MS);
  }, []);

  const stopRefreshTimer = useCallback(() => {
    if (refreshTimer.current) {
      clearInterval(refreshTimer.current);
      refreshTimer.current = null;
    }
  }, []);

  useEffect(() => {
    api.me()
      .then((u) => { setUser(u); identifyUser(u); startRefreshTimer(); })
      .catch(() => { setUser(null); identifyUser(null); })
      .finally(() => setLoading(false));
    return () => stopRefreshTimer();
  }, [startRefreshTimer, stopRefreshTimer]);

  // A dead session (a 401 that survived a token refresh — expired/invalid token,
  // rotated JWT secret) is broadcast by the API client. Drop the user so
  // RequireAuth redirects to /login, instead of the calling page showing a raw
  // "Invalid token" error or silently bouncing to Chat.
  useEffect(() => {
    const handleExpired = () => {
      stopRefreshTimer();
      setUser(null);
      identifyUser(null);
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
  }, [stopRefreshTimer]);

  // Refresh the access token when the tab regains focus after being hidden,
  // so users returning to a stale tab don't get logged out on their next action.
  useEffect(() => {
    const handleVisibility = () => {
      if (document.visibilityState === 'visible' && user) {
        tryRefresh();
      }
    };
    document.addEventListener('visibilitychange', handleVisibility);
    return () => document.removeEventListener('visibilitychange', handleVisibility);
  }, [user]);

  const login = async (email, password) => {
    const res = await api.login(email, password);
    if (res.mfa_required) return res;
    setUser(res);
    identifyUser(res);
    startRefreshTimer();
    return res;
  };

  const mfaLogin = async (mfaToken, code) => {
    const u = await api.mfaVerify(mfaToken, code);
    setUser(u);
    identifyUser(u);
    startRefreshTimer();
    return u;
  };

  const signup = async (email, password, displayName, options) => {
    // Backend no longer issues tokens at signup — the user must verify
    // their email before logging in. Returns { verification_pending, email }
    // and the SignupPage routes to /verify-email-sent on that signal.
    return await api.signup(email, password, displayName, options);
  };

  const oauthCallback = async (provider, code, state) => {
    const res = await api.oauthCallback(provider, code, state);
    if (res.mfa_required) return res;
    setUser(res);
    identifyUser(res);
    startRefreshTimer();
    return res;
  };

  const verifyEmail = async (token) => {
    const u = await api.verifyEmail(token);
    setUser(u);
    identifyUser(u);
    startRefreshTimer();
    return u;
  };

  const logout = async () => {
    stopRefreshTimer();
    await api.logout();
    setUser(null);
    identifyUser(null);
  };

  const refreshUser = async () => {
    try {
      const u = await api.me();
      setUser(u);
      return u;
    } catch {
      return null;
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, mfaLogin, signup, oauthCallback, verifyEmail, logout, refreshUser, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}

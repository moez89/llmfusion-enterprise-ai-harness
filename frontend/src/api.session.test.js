import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, tokenStore, SESSION_EXPIRED_EVENT } from './api';

// A 401 that survives a token refresh means the session is dead. The API
// client must clear the stored tokens and broadcast SESSION_EXPIRED_EVENT so
// AuthProvider can redirect to /login — instead of leaking a raw
// {"detail":"Invalid token"} to the page.

function jsonResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => JSON.stringify(body),
    body: null,
  };
}

describe('api session-expired handling', () => {
  let expired;
  let onExpired;

  beforeEach(() => {
    tokenStore.set({ access_token: 'a.b.c', refresh_token: 'r.e.f' });
    expired = 0;
    onExpired = () => { expired += 1; };
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
  });

  afterEach(() => {
    window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('dispatches the event and clears tokens when a 401 survives refresh', async () => {
    // Every call 401s, including /api/auth/refresh → tryRefresh() returns false.
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(401, { detail: 'Invalid token' })));

    await expect(api.fusionModels()).rejects.toThrow();
    expect(expired).toBe(1);
    expect(tokenStore.getAccess()).toBeNull();
  });

  it('does NOT dispatch when a refresh recovers the session', async () => {
    const fetchMock = vi.fn(async (url) => {
      if (String(url).includes('/api/auth/refresh')) {
        return jsonResponse(200, { access_token: 'new', refresh_token: 'new' });
      }
      // First models call 401s; after refresh the retried call succeeds.
      if (fetchMock.mock.calls.filter(c => String(c[0]).includes('/api/fusion/models')).length <= 1) {
        return jsonResponse(401, { detail: 'expired' });
      }
      return jsonResponse(200, { data: [{ id: 'direct' }] });
    });
    vi.stubGlobal('fetch', fetchMock);

    const res = await api.fusionModels();
    expect(res).toEqual({ data: [{ id: 'direct' }] });
    expect(expired).toBe(0);
    expect(tokenStore.getAccess()).toBe('new');
  });
});

import { ApiError, tokenStore, tryRefresh } from '../../api';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001';

function authHeaders(extra = {}) {
  const h = { 'Content-Type': 'application/json', ...extra };
  const t = tokenStore.getAccess();
  if (t) h['Authorization'] = `Bearer ${t}`;
  return h;
}

async function doFetch(path, options) {
  return fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    ...options,
    headers: authHeaders(options.headers),
  });
}

async function request(path, options = {}) {
  let res = await doFetch(path, options);

  // Access tokens expire after 15 minutes — retry once after a silent refresh
  // so the support widget keeps working across long-running sessions.
  if (res.status === 401 && await tryRefresh()) {
    res = await doFetch(path, options);
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, body.detail || res.statusText);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const supportApi = {
  listGuides() {
    return request('/api/support/guides');
  },

  chat({ ticket_id, message, attachments, request_human }) {
    return request('/api/support/chat', {
      method: 'POST',
      body: JSON.stringify({
        ticket_id: ticket_id || undefined,
        message,
        attachments: attachments || undefined,
        request_human: !!request_human,
      }),
    });
  },

  listMyTickets() {
    return request('/api/support/tickets/mine');
  },

  // Admin
  listAllTickets({ status, category } = {}) {
    const qs = new URLSearchParams();
    if (status) qs.set('status_filter', status);
    if (category) qs.set('category', category);
    const suffix = qs.toString() ? `?${qs}` : '';
    return request(`/api/support/tickets${suffix}`);
  },

  patchTicket(id, patch) {
    return request(`/api/support/tickets/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    });
  },
};

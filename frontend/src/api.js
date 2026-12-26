/**
 * API client for LLM Fusion backend.
 */

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001';

// ─── Token store ─────────────────────────────────────────────────────────────
// We keep JWTs in localStorage as a fallback for browsers (Brave/Safari) that
// block our auth cookies. The cookie path still works when allowed; this is
// belt-and-suspenders so active sessions survive tab/browser restarts.
const ACCESS_KEY = 'lc_access';
const REFRESH_KEY = 'lc_refresh';

export const tokenStore = {
  getAccess() { try { return localStorage.getItem(ACCESS_KEY); } catch { return null; } },
  getRefresh() { try { return localStorage.getItem(REFRESH_KEY); } catch { return null; } },
  set(tokens) {
    try {
      if (tokens?.access_token) localStorage.setItem(ACCESS_KEY, tokens.access_token);
      if (tokens?.refresh_token) localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
    } catch { /* storage unavailable (private mode) — cookies still work */ }
  },
  clear() {
    try { localStorage.removeItem(ACCESS_KEY); localStorage.removeItem(REFRESH_KEY); } catch { /* noop */ }
  },
};

function authHeaders(extra = {}) {
  const headers = { 'Content-Type': 'application/json', ...extra };
  const token = tokenStore.getAccess();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

// Called when a 401 survives a token refresh — i.e. the session is truly dead
// (expired/invalid token, rotated JWT secret). Clears the stored tokens and
// broadcasts a single event; AuthProvider listens for it and drops the user,
// which makes RequireAuth redirect every protected page to /login instead of
// surfacing a raw {"detail":"Invalid token"} error or silently landing on Chat.
export const SESSION_EXPIRED_EVENT = 'lc:session-expired';
function onSessionExpired() {
  tokenStore.clear();
  try { window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT)); } catch { /* SSR/no-DOM */ }
}

// Drain a text/event-stream Response, dispatching each `data:` line as a parsed
// event. Buffers partial lines across network chunks so events split on a chunk
// boundary aren't dropped, and silently ignores `:` heartbeat comments.
async function consumeSSE(res, onEvent) {
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() ?? ''; // keep the incomplete trailing line
    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const event = JSON.parse(line.slice(6));
          onEvent(event.type, event);
        } catch { /* ignore malformed events */ }
      }
      // lines starting with ':' are heartbeat comments — ignored
    }
  }
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: 'include',
    ...options,
    headers: authHeaders(options.headers),
  });

  if (res.status === 401) {
    const refreshed = await tryRefresh();
    if (refreshed) {
      const retry = await fetch(`${API_BASE}${path}`, {
        credentials: 'include',
        ...options,
        headers: authHeaders(options.headers),
      });
      if (!retry.ok) throw new ApiError(retry.status, await retry.text());
      return retry.status === 204 ? null : retry.json();
    }
    onSessionExpired();
    throw new ApiError(401, 'Unauthorized');
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, body.detail ?? res.statusText);
  }

  if (res.status === 204) return null;
  return res.json();
}

export async function tryRefresh() {
  try {
    const res = await fetch(`${API_BASE}/api/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      // Send the stored refresh token too, in case cookies are blocked.
      body: JSON.stringify({ refresh_token: tokenStore.getRefresh() }),
    });
    if (!res.ok) return false;
    const data = await res.json().catch(() => null);
    if (data) tokenStore.set(data);
    return true;
  } catch {
    return false;
  }
}

export class ApiError extends Error {
  // FastAPI errors can carry either a string `detail` or a structured object
  // (e.g. login → 403 { code: 'email_not_verified', email }). Preserve both
  // shapes so callers can branch on err.code without parsing message text.
  constructor(status, detail) {
    const isObj = detail && typeof detail === 'object';
    const message = isObj ? (detail.message || detail.code || 'Request failed') : String(detail);
    super(message);
    this.status = status;
    this.detail = detail;
    this.code = isObj ? detail.code : undefined;
  }
}

// Map an error to a user-facing message that respects the actionable/internal
// split: 4xx carry a safe, user-actionable `detail` from the backend and should
// be surfaced verbatim; 5xx / network / unknown are internal and must stay
// generic so we never leak implementation details (or a *provider's* error).
// 401 is handled separately by callers (token refresh / re-auth).
const ACTIONABLE_STATUSES = new Set([400, 402, 403, 404, 409, 413, 415, 422, 429]);

export function userFacingError(err, fallback = 'Something went wrong. Please try again.') {
  const s = err?.status;
  if (ACTIONABLE_STATUSES.has(s)) return err.message;
  if (typeof s === 'number' && s >= 500) {
    return 'Something went wrong on our end. Please try again in a moment.';
  }
  if (s === undefined) {
    return 'Couldn’t reach the server. Check your connection and try again.';
  }
  return fallback;
}

export const api = {
  // ─── Auth ─────────────────────────────────────────────────────────────────
  async signup(email, password, displayName, { recaptchaToken, referralCode } = {}) {
    // The backend no longer auto-logs the user in — it returns
    // { verification_pending: true, email } and the caller routes to the
    // "check your email" page. We deliberately don't touch tokenStore here.
    return request('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify({
        email, password, display_name: displayName,
        recaptcha_token: recaptchaToken, referral_code: referralCode,
      }),
    });
  },

  async verifyEmail(token) {
    const user = await request('/api/auth/verify-email', {
      method: 'POST',
      body: JSON.stringify({ token }),
    });
    tokenStore.set(user);
    return user;
  },

  async resendVerificationEmail(email) {
    return request('/api/auth/resend-verification-email', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },

  async login(email, password) {
    const res = await request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    if (res.mfa_required) return res;
    tokenStore.set(res);
    return res;
  },

  // ─── OAuth ────────────────────────────────────────────────────────────────
  async oauthAuthorize(provider, referralCode) {
    const qs = referralCode ? `?referral_code=${encodeURIComponent(referralCode)}` : '';
    return request(`/api/auth/oauth/${provider}/authorize${qs}`);
  },

  async oauthCallback(provider, code, state) {
    const res = await request(`/api/auth/oauth/${provider}/callback`, {
      method: 'POST',
      body: JSON.stringify({ code, state }),
    });
    if (!res.mfa_required) tokenStore.set(res);
    return res;
  },

  async logout() {
    try {
      return await request('/api/auth/logout', { method: 'POST' });
    } finally {
      tokenStore.clear();
    }
  },

  async me() {
    return request('/api/auth/me');
  },

  async updateMe(data) {
    return request('/api/auth/me', { method: 'PUT', body: JSON.stringify(data) });
  },

  async changePassword(currentPassword, newPassword) {
    return request('/api/auth/password', {
      method: 'PUT',
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    });
  },

  // ─── Conversations ─────────────────────────────────────────────────────────
  async listConversations() {
    return request('/api/conversations');
  },

  async createConversation(councilId = null) {
    return request('/api/conversations', {
      method: 'POST',
      body: JSON.stringify(councilId ? { council_id: councilId } : {}),
    });
  },

  async getConversation(id) {
    return request(`/api/conversations/${id}`);
  },

  // Rename and/or move a conversation. Pass { title } to rename; pass
  // { folderId } (string or null) to move it into/out of a folder.
  async updateConversation(id, { title, folderId, moveFolder = false } = {}) {
    const body = {};
    if (title !== undefined) body.title = title;
    if (moveFolder) { body.move_folder = true; body.folder_id = folderId ?? null; }
    return request(`/api/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    });
  },

  // ─── Folders ──────────────────────────────────────────────────────────────
  async listFolders() {
    return request('/api/folders');
  },
  async createFolder(name) {
    return request('/api/folders', { method: 'POST', body: JSON.stringify({ name }) });
  },
  async renameFolder(id, name) {
    return request(`/api/folders/${id}`, { method: 'PATCH', body: JSON.stringify({ name }) });
  },
  async deleteFolder(id) {
    return request(`/api/folders/${id}`, { method: 'DELETE' });
  },

  async sendMessage(id, content, { imageDataUrls = [], attachmentIds = [], reasoningHigh = false, effortHigh = false } = {}) {
    return request(`/api/conversations/${id}/message`, {
      method: 'POST',
      body: JSON.stringify({
        content,
        image_data_urls: imageDataUrls,
        attachment_ids: attachmentIds,
        reasoning_high: reasoningHigh,
        effort_high: effortHigh,
      }),
    });
  },

  // POST /api/attachments — persists to R2 when configured and returns an `id`
  // plus metadata. When R2 isn't configured, returns the legacy inline shape
  // ({text, ...} or {data_url, ...}) so local dev still works. Callers
  // disambiguate on `id` presence.
  async uploadAttachment(file) {
    const form = new FormData();
    form.append('file', file);
    const headers = {};
    const token = tokenStore.getAccess();
    if (token) headers['Authorization'] = `Bearer ${token}`;
    const doFetch = () => fetch(`${API_BASE}/api/attachments`, {
      method: 'POST',
      credentials: 'include',
      headers,
      body: form,
    });
    let res = await doFetch();
    if (res.status === 401 && await tryRefresh()) {
      const token2 = tokenStore.getAccess();
      if (token2) headers['Authorization'] = `Bearer ${token2}`;
      res = await doFetch();
    }
    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      throw new ApiError(res.status, body.detail || res.statusText);
    }
    return res.json();
  },

  async deleteAttachment(id) {
    return request(`/api/attachments/${id}`, { method: 'DELETE' });
  },

  async exportConversation(id) {
    const doFetch = () => fetch(`${API_BASE}/api/conversations/${id}/export`, {
      credentials: 'include',
      headers: authHeaders(),
    });
    let res = await doFetch();
    if (res.status === 401 && await tryRefresh()) res = await doFetch();
    if (!res.ok) throw new ApiError(res.status, 'Failed to export conversation');

    const disposition = res.headers.get('Content-Disposition') || '';
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    const filename = match ? match[1] : `conversation-${id}.md`;
    const blob = await res.blob();

    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // ─── Councils ──────────────────────────────────────────────────────────────
  async listCouncils({ includeArchived = false } = {}) {
    const qs = includeArchived ? '?include_archived=true' : '';
    return request(`/api/councils${qs}`);
  },

  async getCouncil(id) {
    return request(`/api/councils/${id}`);
  },

  async createCouncil(data) {
    return request('/api/councils', { method: 'POST', body: JSON.stringify(data) });
  },

  async updateCouncil(id, data) {
    return request(`/api/councils/${id}`, { method: 'PUT', body: JSON.stringify(data) });
  },

  async deleteCouncil(id) {
    return request(`/api/councils/${id}`, { method: 'DELETE' });
  },

  async archiveCouncil(id) {
    return request(`/api/councils/${id}/archive`, { method: 'POST' });
  },

  async unarchiveCouncil(id) {
    return request(`/api/councils/${id}/archive`, { method: 'DELETE' });
  },

  async duplicateCouncil(id) {
    return request(`/api/councils/${id}/duplicate`, { method: 'POST' });
  },

  async setDefaultCouncil(councilId) {
    return request('/api/auth/me', {
      method: 'PUT',
      body: JSON.stringify({ default_council_id: councilId }),
    });
  },

  async getAvailableModels() {
    return request('/api/models/available');
  },

  async getModelsCount() {
    const res = await fetch(`${API_BASE}/api/models/count`);
    if (!res.ok) throw new Error('count fetch failed');
    return res.json();
  },

  // ─── Billing ───────────────────────────────────────────────────────────────
  async getSubscription() {
    return request('/api/billing/subscription');
  },

  async getCredits() {
    return request('/api/billing/credits');
  },

  async getUsage() {
    return request('/api/billing/usage');
  },

  async getCreditPacks() {
    return request('/api/billing/credit-packs');
  },

  async checkoutCredits(body) {
    // body: { pack_id } or { amount_cents }
    return request('/api/billing/checkout/credits', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  },

  async billingPortal() {
    return request('/api/billing/portal', { method: 'POST' });
  },

  // ─── Referrals ─────────────────────────────────────────────────────────────
  async getReferralStatus() {
    return request('/api/referrals/me');
  },

  async trackReferralClick(action) {
    return request('/api/referrals/track-click', {
      method: 'POST',
      body: JSON.stringify({ action }),
    });
  },

  // ─── MFA ────────────────────────────────────────────────────────────────────
  async mfaSetup() {
    return request('/api/auth/mfa/setup', { method: 'POST' });
  },

  async mfaVerifySetup(code) {
    return request('/api/auth/mfa/verify-setup', {
      method: 'POST',
      body: JSON.stringify({ code }),
    });
  },

  async mfaStatus() {
    return request('/api/auth/mfa/status');
  },

  async mfaDisable(code) {
    return request('/api/auth/mfa/disable', {
      method: 'POST',
      body: JSON.stringify({ code }),
    });
  },

  async mfaVerify(mfaToken, code) {
    const API_BASE_URL = API_BASE;
    const res = await fetch(`${API_BASE_URL}/api/auth/mfa/verify`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mfa_token: mfaToken, code }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      throw new ApiError(res.status, body.detail || res.statusText);
    }
    const data = await res.json();
    tokenStore.set(data);
    return data;
  },

  // ─── API Keys ──────────────────────────────────────────────────────────────
  async listApiKeys() {
    return request('/api/keys');
  },

  async createApiKey(name = 'Default') {
    return request('/api/keys', { method: 'POST', body: JSON.stringify({ name }) });
  },

  async renameApiKey(id, name) {
    return request(`/api/keys/${id}`, { method: 'PUT', body: JSON.stringify({ name }) });
  },

  async revokeApiKey(id) {
    return request(`/api/keys/${id}`, { method: 'DELETE' });
  },

  // ─── Benchmarks (public read + admin write) ────────────────────────────────
  async listBenchmarks() {
    // Public — bypass the auth path entirely so it works for anonymous visitors.
    const res = await fetch(`${API_BASE}/api/benchmarks/models`);
    if (!res.ok) throw new ApiError(res.status, 'Failed to load benchmarks');
    return res.json();
  },

  async updateBenchmark(modelId, data) {
    return request(`/api/benchmarks/models/${encodeURIComponent(modelId)}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  async isAdmin() {
    try { return await request('/api/benchmarks/me/is-admin'); }
    catch { return { is_admin: false }; }
  },

  // ─── Admin: product updates ────────────────────────────────────────────────
  async listUpdateDrafts() {
    return request('/api/admin/updates/drafts');
  },

  async sendUpdateDraft(campaignId) {
    return request(`/api/admin/updates/drafts/${encodeURIComponent(campaignId)}/send`, {
      method: 'POST',
    });
  },

  async listUpdateSends() {
    return request('/api/admin/updates/sends');
  },

  // ─── Admin Dashboard ─────────────────────────────────────────────────────────
  async getAdminDashboard(days) {
    const qs = days ? `?days=${days}` : '';
    return request(`/api/admin/dashboard${qs}`);
  },

  // ─── Admin: support tickets ─────────────────────────────────────────────────
  async listSupportTickets({ status, category } = {}) {
    const qs = new URLSearchParams();
    if (status) qs.set('status_filter', status);
    if (category) qs.set('category', category);
    const suffix = qs.toString() ? `?${qs}` : '';
    return request(`/api/support/tickets${suffix}`);
  },

  // Uses POST (not PATCH) for the write: some edge proxies/CDNs in front of the
  // API drop PATCH preflights, which surfaces as an opaque "couldn't reach the
  // server" network error. The backend exposes both verbs for this route.
  async updateSupportTicket(id, patch) {
    return request(`/api/support/tickets/${id}`, {
      method: 'POST',
      body: JSON.stringify(patch),
    });
  },

  async supportTicketCounts({ category } = {}) {
    const qs = category ? `?category=${encodeURIComponent(category)}` : '';
    return request(`/api/support/tickets/counts${qs}`);
  },

  // ─── Code Review ───────────────────────────────────────────────────────────
  // Ingest a public repo by URL → returns the ingest summary ({id, tree, ...}).
  async ingestRepoUrl(gitUrl) {
    return request('/api/code-reviews/ingest-url', {
      method: 'POST',
      body: JSON.stringify({ git_url: gitUrl }),
    });
  },

  // Ingest an uploaded .zip (multipart) → returns the ingest summary.
  async ingestRepoZip(file) {
    const form = new FormData();
    form.append('file', file);
    const headers = {};
    const token = tokenStore.getAccess();
    if (token) headers['Authorization'] = `Bearer ${token}`;
    const doFetch = () => fetch(`${API_BASE}/api/code-reviews/ingest-zip`, {
      method: 'POST', credentials: 'include', headers, body: form,
    });
    let res = await doFetch();
    if (res.status === 401 && await tryRefresh()) {
      const t = tokenStore.getAccess();
      if (t) headers['Authorization'] = `Bearer ${t}`;
      res = await doFetch();
    }
    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }));
      throw new ApiError(res.status, body.detail || res.statusText);
    }
    return res.json();
  },

  async ingestRepoGithub(fullName) {
    return request('/api/code-reviews/ingest-github', {
      method: 'POST',
      body: JSON.stringify({ full_name: fullName }),
    });
  },

  async listCodeReviews() {
    return request('/api/code-reviews');
  },

  // ─── GitHub connect (private repos) ─────────────────────────────────────────
  async githubStatus() {
    return request('/api/github/status');
  },

  async githubAuthorizeUrl() {
    return request('/api/github/authorize');
  },

  async githubRepos() {
    return request('/api/github/repos');
  },

  async githubDisconnect() {
    return request('/api/github/disconnect', { method: 'DELETE' });
  },

  async getCodeReview(id) {
    return request(`/api/code-reviews/${id}`);
  },

  async exportCodeReview(id) {
    const doFetch = () => fetch(`${API_BASE}/api/code-reviews/${id}/export`, {
      credentials: 'include', headers: authHeaders(),
    });
    let res = await doFetch();
    if (res.status === 401 && await tryRefresh()) res = await doFetch();
    if (!res.ok) throw new ApiError(res.status, 'Failed to export review');
    const disposition = res.headers.get('Content-Disposition') || '';
    const match = /filename="?([^";]+)"?/i.exec(disposition);
    const filename = match ? match[1] : `code-review-${id}.md`;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  },

  // Run the council over an ingested review. Single SSE round-trip: a
  // `review_start` event, periodic heartbeats, then `review_complete` carrying
  // all three stages. Uses consumeSSE so the large completion payload is
  // assembled correctly even when split across network chunks.
  async runCodeReviewStream(reviewId, { focus = null, councilId = null, level = 'medium' }, onEvent) {
    const body = JSON.stringify({ focus, council_id: councilId, level });
    const url = `${API_BASE}/api/code-reviews/${reviewId}/run/stream`;
    let res = await fetch(url, { method: 'POST', credentials: 'include', headers: authHeaders(), body });
    if (res.status === 401 && await tryRefresh()) {
      res = await fetch(url, { method: 'POST', credentials: 'include', headers: authHeaders(), body });
    }
    if (!res.ok) throw new ApiError(res.status, 'Failed to run review');

    await consumeSSE(res, onEvent);
  },

  // ─── Streaming ─────────────────────────────────────────────────────────────
  async sendMessageStream(conversationId, content, onEvent, { imageDataUrls = [], attachmentIds = [], reasoningHigh = false, effortHigh = false } = {}) {
    const body = JSON.stringify({
      content,
      image_data_urls: imageDataUrls,
      attachment_ids: attachmentIds,
      reasoning_high: reasoningHigh,
      effort_high: effortHigh,
    });
    let res = await fetch(`${API_BASE}/api/conversations/${conversationId}/message/stream`, {
      method: 'POST',
      credentials: 'include',
      headers: authHeaders(),
      body,
    });

    // Transparently refresh once on auth expiry, then retry the stream.
    if (res.status === 401 && await tryRefresh()) {
      res = await fetch(`${API_BASE}/api/conversations/${conversationId}/message/stream`, {
        method: 'POST',
        credentials: 'include',
        headers: authHeaders(),
        body,
      });
    }

    if (!res.ok) {
      // Surface the backend's reason (e.g. a 402 "out of credits" detail)
      // instead of a hardcoded generic string, mirroring request() above.
      const body = await res.json().catch(() => ({ detail: 'Failed to send message' }));
      throw new ApiError(res.status, body.detail ?? 'Failed to send message');
    }

    await consumeSSE(res, onEvent);
  },

  // Option C — user accepted (or declined) a chairman-suggested council rerun.
  // On accept the backend persists the rewritten question as a new user turn
  // and streams the resulting council fan-out; this consumes that SSE just
  // like sendMessageStream. On decline the backend returns 204 (no body);
  // onEvent is never called.
  async councilRerun(conversationId, sourceMessageId, rewrittenQuestion, accepted, onEvent) {
    const body = JSON.stringify({
      source_message_id: sourceMessageId,
      rewritten_question: rewrittenQuestion,
      accepted,
    });
    const url = `${API_BASE}/api/conversations/${conversationId}/message/council-rerun`;
    let res = await fetch(url, {
      method: 'POST', credentials: 'include', headers: authHeaders(), body,
    });
    if (res.status === 401 && await tryRefresh()) {
      res = await fetch(url, {
        method: 'POST', credentials: 'include', headers: authHeaders(), body,
      });
    }
    if (!res.ok && res.status !== 204) throw new ApiError(res.status, 'Failed to rerun council');
    if (res.status === 204) return;  // decline path — no stream to consume
    await consumeSSE(res, onEvent);
  },

  // Re-attach to an in-flight council run (after a tab close or network blip).
  // The backend replays buffered progress then streams the remainder; if the run
  // already finished it sends a single 'reload' event so the caller refetches.
  async reconnectMessageStream(conversationId, messageId, onEvent) {
    const url = `${API_BASE}/api/conversations/${conversationId}/message/${messageId}/stream`;
    let res = await fetch(url, { method: 'GET', credentials: 'include', headers: authHeaders() });
    if (res.status === 401 && await tryRefresh()) {
      res = await fetch(url, { method: 'GET', credentials: 'include', headers: authHeaders() });
    }
    if (!res.ok) throw new ApiError(res.status, 'Failed to reconnect to stream');
    await consumeSSE(res, onEvent);
  },

  // ─── Fusion (enterprise anonymized chat) ────────────────────────────────
  // Proxied through /api/fusion/* so the gateway key never leaves the server.
  async fusionModels() {
    const send = () => fetch(`${API_BASE}/api/fusion/models`, {
      credentials: 'include', headers: authHeaders(),
    });
    let res = await send();
    if (res.status === 401 && await tryRefresh()) res = await send();
    if (res.status === 401) onSessionExpired();
    if (!res.ok) throw new ApiError(res.status, 'Failed to load Fusion models');
    return res.json();
  },

  // Session-gated admin proxy (ADMIN_EMAILS). The gateway key is applied
  // server-side; the browser only ever sends the user's own JWT.
  async fusionAdmin(path, options = {}) {
    const send = () => fetch(`${API_BASE}/api/fusion/admin/${path}`, {
      credentials: 'include',
      headers: authHeaders(options.json ? { 'Content-Type': 'application/json' } : {}),
      method: options.method || 'GET',
      body: options.json ? JSON.stringify(options.json) : undefined,
    });
    let res = await send();
    if (res.status === 401 && await tryRefresh()) res = await send();
    if (res.status === 401) onSessionExpired();
    const text = await res.text();
    let body;
    try { body = JSON.parse(text); } catch { body = text; }
    if (!res.ok) {
      throw new ApiError(res.status, (body && body.detail) || text.slice(0, 140));
    }
    return body;
  },

  // Streams OpenAI-shape SSE chunks; onDelta(text) per content delta,
  // onDone() at [DONE].
  async fusionChat({ model, messages, conversationId }, onDelta, onDone) {
    const send = () => fetch(`${API_BASE}/api/fusion/chat`, {
      method: 'POST',
      credentials: 'include',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ model, messages, conversation_id: conversationId }),
    });
    let res = await send();
    if (res.status === 401 && await tryRefresh()) res = await send();
    if (res.status === 401) onSessionExpired();
    if (!res.ok) throw new ApiError(res.status, await res.text());
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() ?? '';
      for (const line of lines) {
        if (!line.startsWith('data:')) continue;
        const payload = line.slice(5).trim();
        if (payload === '[DONE]') { if (onDone) onDone(); continue; }
        try {
          const chunk = JSON.parse(payload);
          const delta = (chunk.choices && chunk.choices[0] && chunk.choices[0].delta
            && chunk.choices[0].delta.content) || '';
          if (delta) onDelta(delta);
        } catch { /* ignore malformed chunk */ }
      }
    }
  },
};

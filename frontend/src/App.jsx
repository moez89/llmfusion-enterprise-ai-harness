import { useState, useEffect, useRef } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useNavigate, useLocation } from 'react-router-dom';
import { fireReadyNotification } from './notifications';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import Sidebar from './components/Sidebar';
import ChatInterface from './components/ChatInterface';
import CodeReviewPage from './pages/CodeReviewPage';
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import VerifyEmailSentPage from './pages/VerifyEmailSentPage';
import VerifyEmailPage from './pages/VerifyEmailPage';
import OAuthCallbackPage from './pages/OAuthCallbackPage';
import LandingPage from './pages/LandingPage';
import BenchmarksPage from './pages/BenchmarksPage';
import ConfidencePage from './pages/ConfidencePage';
import VsRoutersPage from './pages/VsRoutersPage';
import FusionPage from './pages/FusionPage';
import FusionAdminPage from './pages/FusionAdminPage';
import VsSingleModelPage from './pages/VsSingleModelPage';
import UseCasesPage from './pages/UseCasesPage';
import ModelsPage from './pages/ModelsPage';
import MethodologyPage from './pages/MethodologyPage';
import FaqPage from './pages/FaqPage';
import CouncilsPage from './pages/CouncilsPage';
import CouncilBuilderPage from './pages/CouncilBuilderPage';
import BillingPage from './pages/BillingPage';
import SettingsPage from './pages/SettingsPage';
import ReferralsPage from './pages/ReferralsPage';
import ApiDocsPage from './pages/ApiDocsPage';
import AdminUpdatesPage from './pages/AdminUpdatesPage';
import AdminDashboardPage from './pages/AdminDashboardPage';
import SupportTicketsPage from './pages/SupportTicketsPage';
import SupportButton from './components/support/SupportButton';
import MfaBanner from './components/MfaBanner';
import ConsentBanner from './components/ConsentBanner';
import MigrationBanner from './components/MigrationBanner';
import PrivacyPolicyPage from './pages/PrivacyPolicyPage';
import TermsOfServicePage from './pages/TermsOfServicePage';
import DevelopersPage from './pages/DevelopersPage';
import { api, userFacingError } from './api';
import './App.css';

// ─── Dashboard topbar ──────────────────────────────────────────────────────

export function DashboardTopbar({ onMenuClick }) {
  const location = useLocation();
  const navigate = useNavigate();

  // Order matters: the label is chosen by the FIRST key that prefixes the
  // current path, so more-specific routes must come before their parents
  // (e.g. /app/fusion-admin before /app/fusion, /app/councils/new before
  // /app/councils) or the parent would swallow the child.
  const crumbs = {
    '/app/chat': 'Chat',
    '/app/code-review': 'Code Review',
    '/app/fusion-admin': 'Fusion Admin',
    '/app/fusion': 'Fusion',
    '/app/councils/new': 'New Council',
    '/app/councils': 'My Councils',
    '/app/billing': 'Billing & Usage',
    '/app/referrals': 'Refer & Earn',
    '/app/api-keys': 'API Keys & Docs',
    '/app/settings': 'Settings',
    '/app/admin/dashboard': 'Dashboard',
    '/app/admin/updates': 'Product Updates',
    '/app/support/tickets': 'Support tickets',
  };

  // An unmapped /app/* path falls back to 'Dashboard' rather than collapsing
  // to 'Chat' — a missing crumb must never mislabel the page as the chat view.
  const key = Object.keys(crumbs).find(k => location.pathname.startsWith(k));
  const label = (key && crumbs[key]) || 'Dashboard';
  const isCouncils = location.pathname === '/app/councils';

  return (
    <div className="dash-topbar">
      <div className="dash-topbar-left">
        <button data-testid="topbar-hamburger" className="dash-hamburger" onClick={onMenuClick} aria-label="Open menu">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="3" y1="6" x2="21" y2="6" />
            <line x1="3" y1="12" x2="21" y2="12" />
            <line x1="3" y1="18" x2="21" y2="18" />
          </svg>
        </button>
        <span className="dash-topbar-title">{label}</span>
      </div>
      {isCouncils && (
        <button data-testid="topbar-new-council" className="dash-topbar-action" onClick={() => navigate('/app/councils/new')}>
          + New council
        </button>
      )}
    </div>
  );
}

// ─── Protected chat shell ──────────────────────────────────────────────────

function ChatApp() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [conversations, setConversations] = useState([]);
  const [folders, setFolders] = useState([]);
  const [folderLimit, setFolderLimit] = useState(10);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [currentConversation, setCurrentConversation] = useState(null);
  const [councils, setCouncils] = useState([]);
  const [selectedCouncilId, setSelectedCouncilId] = useState(null); // explicit user pick, if any
  // { [model_id]: { supports_images: bool, name, ... } } — used by ChatInterface to
  // warn when an image is attached to a council with non-vision members.
  const [modelRegistry, setModelRegistry] = useState({});
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  // Tracks which generating assistant message ids we've already re-attached to,
  // so opening/refreshing a conversation mid-run doesn't spawn duplicate streams.
  const reconnectingRef = useRef(new Set());

  // Council members expected to answer (chairman excluded), so the per-member
  // status roster can show "thinking" placeholders before responses arrive.
  const expectedMembers = (councilId) => {
    const c = councils.find((cc) => cc.id === councilId);
    if (!c) return [];
    return (c.member_models ?? []).filter((m) => m !== c.chairman_model);
  };

  const loadCouncils = async () => {
    try {
      setCouncils(await api.listCouncils());
    } catch { /* non-fatal: selector/sidebar just show empty */ }
  };

  // One-time load of the model registry; cached in OpenRouter for 1h server-side.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { models = [] } = await api.getAvailableModels();
        if (cancelled) return;
        const byId = {};
        for (const m of models) byId[m.id] = m;
        setModelRegistry(byId);
      } catch { /* non-fatal: warning banner just won't render */ }
    })();
    return () => { cancelled = true; };
  }, []);

  // Refresh councils on mount and whenever we return to chat, so edits made on the
  // councils pages are reflected in the sidebar list and the selector.
  useEffect(() => {
    if (location.pathname.startsWith('/app/chat') || location.pathname === '/app') {
      loadCouncils();
    }
  }, [location.pathname]);

  // Effective council, in priority order: the user's explicit pick → a council passed via
  // navigation state (CouncilsPage "Use") → the persisted default → the first available.
  const effectiveCouncilId =
    selectedCouncilId ??
    location.state?.councilId ??
    user?.default_council_id ??
    councils[0]?.id ??
    null;

  const loadConversations = async () => {
    try {
      setConversations(await api.listConversations());
      setError(null);
    } catch (err) {
      if (err.status === 401) { await logout(); navigate('/login'); return; }
      setError(userFacingError(err, 'Could not load your conversations. Please try again.'));
    }
  };

  const loadConversation = async (id) => {
    try {
      setCurrentConversation(await api.getConversation(id));
      setError(null);
    } catch (err) {
      if (err.status === 401) { await logout(); navigate('/login'); return; }
      setError(userFacingError(err, 'Could not open that conversation. Please try again.'));
    }
  };

  const loadFolders = async () => {
    try {
      const data = await api.listFolders();
      setFolders(data.folders || []);
      if (typeof data.limit === 'number') setFolderLimit(data.limit);
    } catch { /* folders are non-critical; ignore */ }
  };

  // ─── Folder + conversation organise handlers ────────────────────────────────
  const handleCreateFolder = async (name) => {
    await api.createFolder(name);
    await loadFolders();
  };
  const handleRenameFolder = async (id, name) => {
    await api.renameFolder(id, name);
    await loadFolders();
  };
  const handleDeleteFolder = async (id) => {
    await api.deleteFolder(id);
    // Conversations in the folder become unfiled — refresh both lists.
    await Promise.all([loadFolders(), loadConversations()]);
  };
  const handleRenameConversation = async (id, title) => {
    await api.updateConversation(id, { title });
    setConversations(prev => prev.map(c => (c.id === id ? { ...c, title } : c)));
  };
  const handleMoveConversation = async (id, folderId) => {
    await api.updateConversation(id, { moveFolder: true, folderId });
    setConversations(prev => prev.map(c => (c.id === id ? { ...c, folder_id: folderId } : c)));
    loadFolders(); // refresh per-folder counts
  };

  useEffect(() => { loadConversations(); loadFolders(); }, []);

  // Lock the document to the dynamic viewport while the chat shell is mounted.
  // `.app` is a fixed-height flex shell whose inner message list owns all
  // scrolling, but the global `min-height: 100vh` on body/#root resolves to the
  // *large* mobile viewport — so when the address bar is showing, the document
  // itself grows taller than the screen and scrolls, dragging the topbar (and
  // its menu button) out of reach. Scoping this to a body class keeps the
  // long-scrolling marketing pages unaffected.
  useEffect(() => {
    document.body.classList.add('chat-shell-active');
    return () => document.body.classList.remove('chat-shell-active');
  }, []);

  useEffect(() => {
    // Skip the fetch when we already hold the matching conversation
    // object — handleSendMessage sets currentConversation alongside
    // currentConversationId when it creates a new chat, and we must
    // not race a getConversation() over the optimistic user/assistant
    // pair (that wipes them and the in-flight stream's events have
    // nothing to update).
    if (!currentConversationId) return;
    if (currentConversation?.id === currentConversationId) return;
    loadConversation(currentConversationId);
  }, [currentConversationId]);

  // Selecting a council (sidebar or selector) returns to a fresh composer with that
  // council active, so the next message is created under the chosen council.
  const handleCouncilChange = (councilId) => {
    setSelectedCouncilId(councilId);
    setCurrentConversationId(null);
    setCurrentConversation(null);
  };

  // "New conversation" returns the user to the landing composer with the
  // currently-selected council still active and freely changeable. The
  // backend conversation is created on the first message send
  // (handleSendMessage) so nothing is persisted until the user actually
  // asks something — avoids empty rows and lets them switch councils.
  const handleNewConversation = (councilId = null) => {
    if (councilId) setSelectedCouncilId(councilId);
    setCurrentConversationId(null);
    setCurrentConversation(null);
    setError(null);
  };

  // Shared SSE handler for both a fresh send and a reconnect. It always targets
  // the last message (the in-flight assistant turn) and updates it immutably.
  const makeStreamHandler = (convId) => (eventType, event) => {
    const setLast = (mutate) => setCurrentConversation(prev => {
      if (!prev?.messages?.length) return prev;
      const msgs = [...prev.messages];
      const i = msgs.length - 1;
      const last = { ...msgs[i] };
      mutate(last);
      msgs[i] = last;
      return { ...prev, messages: msgs };
    });
    const markModel = (last, stage, model, failed) => {
      const p = { ...(last.progress || {}) };
      p[stage] = { ...(p[stage] || {}), [model]: failed ? 'failed' : 'done' };
      last.progress = p;
    };
    switch (eventType) {
      case 'message_id':
        setLast(m => { m.messageId = event.message_id; });
        break;
      case 'stage1_start':
        setLast(m => { m.loading = { ...m.loading, stage1: true }; });
        break;
      case 'stage1_token':
        // Append a streamed token to its model's live transcript (plain text;
        // markdown is rendered once the full stage completes).
        setLast(m => {
          const s = { ...(m.stream || {}) };
          const s1 = { ...(s.stage1 || {}) };
          s1[event.data.model] = (s1[event.data.model] || '') + event.data.delta;
          s.stage1 = s1;
          m.stream = s;
        });
        break;
      case 'stage1_model_complete':
        setLast(m => markModel(m, 'stage1', event.data.model, event.data.failed));
        break;
      case 'stage1_complete':
        setLast(m => { m.stage1 = event.data; m.loading = { ...m.loading, stage1: false }; });
        break;
      case 'stage2_start':
        setLast(m => { m.loading = { ...m.loading, stage2: true }; });
        break;
      case 'stage2_model_complete':
        setLast(m => markModel(m, 'stage2', event.data.model, event.data.failed));
        break;
      case 'stage2_complete':
        setLast(m => { m.stage2 = event.data; m.metadata = event.metadata; m.loading = { ...m.loading, stage2: false }; });
        break;
      case 'stage3_start':
        setLast(m => { m.loading = { ...m.loading, stage3: true }; });
        break;
      case 'stage3_token':
        setLast(m => {
          const s = { ...(m.stream || {}) };
          s.stage3 = (s.stage3 || '') + event.data.delta;
          m.stream = s;
        });
        break;
      case 'stage3_complete':
        setLast(m => { m.stage3 = event.data; m.loading = { ...m.loading, stage3: false }; });
        break;
      // --- Option C (context-aware council) — chairman turn events ---
      case 'clarification_start':
        setLast(m => { m.loading = { ...m.loading, chairman: true }; });
        break;
      case 'clarification_complete':
        // The chairman asked for more context before sending to the council.
        // Stash everything the renderer needs to show the clarification card.
        setLast(m => {
          m.turn_type = 'clarification';
          m.content = event.data?.content || '';
          m.clarifying_questions = event.data?.clarifying_questions || [];
          m.round_number = event.data?.round_number;
          m.loading = { ...m.loading, chairman: false };
        });
        break;
      case 'clarification_ready':
        // Chairman approved the question; council fan-out follows. Clear
        // the chairman spinner so the stage1/2/3 renderers own the card
        // (otherwise both would render simultaneously while the council
        // works).
        setLast(m => {
          m.clarified_question = event.data?.clarified_question;
          m.loading = { ...m.loading, chairman: false };
        });
        break;
      case 'chairman_followup_start':
        setLast(m => { m.loading = { ...m.loading, chairman: true }; });
        break;
      case 'chairman_followup_escalated':
        // Chairman couldn't answer — council fan-out takes over. Clear
        // the chairman spinner so the stage1/2/3 renderers own the card.
        setLast(m => { m.loading = { ...m.loading, chairman: false }; });
        break;
      case 'chairman_followup_complete':
        setLast(m => {
          m.turn_type = 'chairman_only';
          m.content = event.data?.answer || '';
          m.suggests_council_rerun = !!event.data?.suggests_council_rerun;
          m.rewritten_question = event.data?.rewritten_question || null;
          m.rationale = event.data?.rationale || '';
          // The backend persists with escalation_accepted=null; the UI
          // shows the rerun button until the user clicks accept/decline.
          m.escalation_suggested = !!event.data?.suggests_council_rerun;
          m.escalation_accepted = null;
          m.loading = { ...m.loading, chairman: false };
        });
        break;
      case 'title_complete':
        loadConversations();
        break;
      case 'reload':
        // Run finished server-side and was already evicted from memory; the DB
        // holds the full answer, so just refetch the conversation.
        loadConversation(convId);
        setIsLoading(false);
        break;
      case 'complete':
        // Defensive: clear every loading flag too. If any intermediate
        // event was dropped (network blip, evicted hub run), some
        // loading.* flag could otherwise stick true and the spinner
        // would render forever even though the run is finished.
        setLast(m => {
          m.status = 'complete';
          m.loading = { stage1: false, stage2: false, stage3: false, chairman: false };
        });
        loadConversations();
        setIsLoading(false);
        fireReadyNotification();
        break;
      case 'error':
        setLast(m => { m.status = 'failed'; m.error = event.message; });
        setIsLoading(false);
        break;
    }
  };

  const handleSendMessage = async (content, { imageDataUrls = [], attachmentIds = [], reasoningHigh = false, effortHigh = false } = {}) => {
    setIsLoading(true);
    try {
      // Auto-create a conversation on first send (landing composer has no conversation yet).
      let convId = currentConversationId;
      if (!convId) {
        const conv = await api.createConversation(effectiveCouncilId);
        convId = conv.id;
        setConversations(prev => [{ id: conv.id, created_at: conv.created_at, message_count: 0, title: conv.title }, ...prev]);
        setCurrentConversationId(conv.id);
        setCurrentConversation(conv);
      }

      const userMessage = { role: 'user', content };
      setCurrentConversation(prev => ({ ...prev, messages: [...(prev?.messages ?? []), userMessage] }));

      const assistantMessage = {
        role: 'assistant', stage1: null, stage2: null, stage3: null, metadata: null,
        status: 'generating',
        // turn_type is populated by the SSE handler from whatever flow the
        // backend takes: 'council_run' (existing fan-out), 'clarification'
        // (chairman asked for context), or 'chairman_only' (follow-up
        // answered by the advisor directly). Stays null until events arrive.
        turn_type: null,
        content: null,
        clarifying_questions: null,
        // Chairman-only escalation fields — set by chairman_followup_complete.
        suggests_council_rerun: false,
        rewritten_question: null,
        rationale: '',
        escalation_suggested: false,
        escalation_accepted: null,
        // Seed the expected roster so each council member shows a status before
        // its response lands; chairman is excluded (it only runs Stage 3).
        councilModels: expectedMembers(effectiveCouncilId),
        progress: { stage1: {}, stage2: {} },
        // Live token transcripts: per-model for Stage 1, single string for Stage 3.
        stream: { stage1: {}, stage3: '' },
        loading: { stage1: false, stage2: false, stage3: false, chairman: false },
      };
      setCurrentConversation(prev => ({ ...prev, messages: [...prev.messages, assistantMessage] }));

      await api.sendMessageStream(convId, content, makeStreamHandler(convId), { imageDataUrls, attachmentIds, reasoningHigh, effortHigh });
    } catch (err) {
      if (err?.status === 401) { await logout(); navigate('/login'); return; }
      // A 402 means the council never ran because the balance is depleted
      // (it can sit slightly negative — authorize requires > 0, the final
      // deduction has no floor). This is not a dropped connection, so don't
      // tell the user to "refresh to reconnect" — surface the backend's
      // recharge prompt instead.
      const outOfCredits = err?.status === 402;
      // A true network drop (no HTTP status) may leave the run going on the
      // backend, so "refresh to reconnect" is the right advice there. A real
      // HTTP error (5xx, or an actionable 4xx) is not a dropped connection —
      // surface the classified cause instead of blaming the network.
      const networkDrop = err?.status === undefined;
      const failureMessage = outOfCredits
        ? (err?.message || 'You’re out of credits. Top up your balance from the Billing page to continue.')
        : userFacingError(err, 'The answer was interrupted. Please try again.');
      // Don't roll back the optimistic messages: by the time
      // sendMessageStream returns, the backend has typically already
      // persisted the user turn and started the assistant run. Wiping
      // them locally would make the chat look like nothing was sent
      // (and the saved conversation in the sidebar would look empty
      // when re-opened). Instead, mark the in-flight assistant turn
      // as failed so the existing "Something interrupted this answer"
      // affordance renders, and keep the user's text on screen.
      setCurrentConversation(prev => {
        if (!prev?.messages?.length) return prev;
        const msgs = [...prev.messages];
        const last = msgs[msgs.length - 1];
        if (last?.role === 'assistant') {
          msgs[msgs.length - 1] = {
            ...last,
            status: 'failed',
            errorKind: outOfCredits ? 'credits' : 'connection',
            error: failureMessage,
            loading: { stage1: false, stage2: false, stage3: false, chairman: false },
          };
        }
        return { ...prev, messages: msgs };
      });
      setError(
        outOfCredits ? failureMessage
        : networkDrop ? 'The connection dropped while the council was running. Your message was saved — refresh to reconnect.'
        : failureMessage);
      setIsLoading(false);
    }
  };

  // Option C — user accepted (or declined) a chairman-suggested council rerun.
  // On accept, the backend persists the rewritten question as a new user turn
  // and streams the council fan-out. We seed an optimistic user+assistant
  // pair (same shape as handleSendMessage) so the rerun renders progressively
  // alongside the chairman_only turn that suggested it. On decline, no stream
  // — just mark the source message's escalation_accepted locally.
  const handleCouncilRerun = async (sourceMessageId, rewrittenQuestion, accepted) => {
    const convId = currentConversationId;
    if (!convId) return;
    if (!accepted) {
      // Decline path: stamp locally so the rerun affordance hides.
      setCurrentConversation(prev => prev ? ({
        ...prev,
        messages: prev.messages.map(m =>
          m.id === sourceMessageId ? { ...m, escalation_accepted: false } : m
        ),
      }) : prev);
      try {
        await api.councilRerun(convId, sourceMessageId, rewrittenQuestion, false, () => {});
      } catch (err) {
        if (err?.status === 401) { await logout(); navigate('/login'); return; }
        // Revert the optimistic stamp on failure.
        setCurrentConversation(prev => prev ? ({
          ...prev,
          messages: prev.messages.map(m =>
            m.id === sourceMessageId ? { ...m, escalation_accepted: null } : m
          ),
        }) : prev);
      }
      return;
    }

    setIsLoading(true);
    try {
      // Mark the source message as accepted; seed an optimistic user turn
      // (the chairman's rewrite) and a pending assistant council_run turn.
      const userMessage = { role: 'user', content: rewrittenQuestion };
      const assistantMessage = {
        role: 'assistant', stage1: null, stage2: null, stage3: null, metadata: null,
        status: 'generating',
        turn_type: 'council_run',
        content: null,
        councilModels: expectedMembers(effectiveCouncilId),
        progress: { stage1: {}, stage2: {} },
        stream: { stage1: {}, stage3: '' },
        loading: { stage1: false, stage2: false, stage3: false, chairman: false },
      };
      setCurrentConversation(prev => prev ? ({
        ...prev,
        messages: [
          ...prev.messages.map(m =>
            m.id === sourceMessageId ? { ...m, escalation_accepted: true } : m
          ),
          userMessage,
          assistantMessage,
        ],
      }) : prev);

      await api.councilRerun(convId, sourceMessageId, rewrittenQuestion, true, makeStreamHandler(convId));
    } catch (err) {
      if (err?.status === 401) { await logout(); navigate('/login'); return; }
      // Roll back the optimistic pair on failure.
      setCurrentConversation(prev => prev ? ({
        ...prev,
        messages: prev.messages.slice(0, -2).map(m =>
          m.id === sourceMessageId ? { ...m, escalation_accepted: null } : m
        ),
      }) : prev);
      setError('Council rerun failed. Please try again.');
      setIsLoading(false);
    }
  };

  // Resume an in-flight answer: if the open conversation's last assistant turn is
  // still 'generating' (e.g. the user closed the tab and came back), re-attach to
  // its live stream. The run keeps going server-side regardless, so this just
  // reconnects the UI and fills in whatever is left.
  useEffect(() => {
    const msgs = currentConversation?.messages;
    if (!msgs?.length) return;
    const last = msgs[msgs.length - 1];
    if (last.role !== 'assistant' || last.status !== 'generating') return;
    const mid = last.id || last.messageId;
    if (!mid || reconnectingRef.current.has(mid)) return;
    reconnectingRef.current.add(mid);

    const convId = currentConversation.id;
    setIsLoading(true);
    // Seed roster + progress from whatever stages are already persisted.
    setCurrentConversation(prev => {
      const arr = [...prev.messages];
      const i = arr.length - 1;
      const m = { ...arr[i] };
      m.councilModels = m.councilModels?.length ? m.councilModels : expectedMembers(prev.council_id);
      const prog = { stage1: {}, stage2: {} };
      for (const r of (m.stage1 || [])) prog.stage1[r.model] = 'done';
      for (const r of (m.stage2 || [])) prog.stage2[r.model] = 'done';
      m.progress = prog;
      m.stream = { stage1: {}, stage3: '' };
      m.loading = { stage1: !m.stage1, stage2: m.stage1 && !m.stage2, stage3: m.stage2 && !m.stage3 };
      arr[i] = m;
      return { ...prev, messages: arr };
    });

    (async () => {
      try {
        await api.reconnectMessageStream(convId, mid, makeStreamHandler(convId));
      } catch {
        loadConversation(convId); // fall back to the final persisted state
      } finally {
        reconnectingRef.current.delete(mid);
        setIsLoading(false);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentConversation?.id, currentConversation?.messages?.length]);

  return (
    <div className="app">
      {error && (
        <div className="app-error-banner">
          {error} &nbsp;
          <button data-testid="app-error-close" onClick={() => setError(null)} className="app-error-close">✕</button>
        </div>
      )}
      {sidebarOpen && (
        <div className="app-overlay" onClick={() => setSidebarOpen(false)} />
      )}
      <Sidebar
        conversations={conversations}
        folders={folders}
        folderLimit={folderLimit}
        onCreateFolder={handleCreateFolder}
        onRenameFolder={handleRenameFolder}
        onDeleteFolder={handleDeleteFolder}
        onRenameConversation={handleRenameConversation}
        onMoveConversation={handleMoveConversation}
        currentConversationId={currentConversationId}
        onSelectConversation={setCurrentConversationId}
        onNewConversation={handleNewConversation}
        onLogout={async () => { await logout(); navigate('/login'); }}
        councils={councils}
        activeCouncilId={effectiveCouncilId}
        onCouncilChange={handleCouncilChange}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />
      <div className="app-main">
        <DashboardTopbar onMenuClick={() => setSidebarOpen(true)} />
        <MfaBanner mfaEnabled={user?.mfa_enabled} />
        <SupportButton />
        <div className="app-content">
          <Routes>
            <Route path="chat" element={
              <ChatInterface
                conversation={currentConversation}
                onSendMessage={handleSendMessage}
                onCouncilRerun={handleCouncilRerun}
                isLoading={isLoading}
                councils={councils}
                activeCouncilId={effectiveCouncilId}
                onCouncilChange={handleCouncilChange}
                modelRegistry={modelRegistry}
              />
            } />
            <Route path="code-review" element={<CodeReviewPage />} />
            <Route path="fusion" element={<FusionPage />} />
            <Route path="fusion-admin" element={<FusionAdminPage />} />
            <Route path="councils" element={<CouncilsPage />} />
            <Route path="councils/new" element={<CouncilBuilderPage />} />
            <Route path="councils/:id/edit" element={<CouncilBuilderPage />} />
            <Route path="billing" element={<BillingPage />} />
            <Route path="referrals" element={<ReferralsPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="api-keys" element={<ApiDocsPage />} />
            <Route path="admin/updates" element={<AdminUpdatesPage />} />
            <Route path="admin/dashboard" element={<AdminDashboardPage />} />
            <Route path="support/tickets" element={<SupportTicketsPage />} />
            <Route path="*" element={<Navigate to="chat" replace />} />
          </Routes>
        </div>
      </div>
    </div>
  );
}

// ─── Route guard ───────────────────────────────────────────────────────────

function RequireAuth({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh', color: '#666' }}>Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

// ─── Root ──────────────────────────────────────────────────────────────────

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <MigrationBanner />
        <ConsentBanner />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/benchmarks" element={<BenchmarksPage />} />
          <Route path="/confidence" element={<ConfidencePage />} />
          <Route path="/vs-routers" element={<VsRoutersPage />} />
          <Route path="/vs-single-model" element={<VsSingleModelPage />} />
          <Route path="/use-cases" element={<UseCasesPage />} />
          <Route path="/models" element={<ModelsPage />} />
          <Route path="/methodology" element={<MethodologyPage />} />
          <Route path="/faq" element={<FaqPage />} />
          <Route path="/privacy" element={<PrivacyPolicyPage />} />
          <Route path="/terms" element={<TermsOfServicePage />} />
          <Route path="/developers" element={<DevelopersPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />
          <Route path="/verify-email-sent" element={<VerifyEmailSentPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route path="/auth/:provider/callback" element={<OAuthCallbackPage />} />
          <Route path="/app/*" element={<RequireAuth><ChatApp /></RequireAuth>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { api } from '../api';
import BrandMark from './BrandMark';
import './Sidebar.css';

/* ─── SVG nav icons ──────────────────────────────────────────────────────── */
function IconChat() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </svg>
  );
}

function IconCode() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="16 18 22 12 16 6" />
      <polyline points="8 6 2 12 8 18" />
    </svg>
  );
}

function IconKey() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="7.5" cy="15.5" r="5.5" />
      <path d="M21 2l-9.6 9.6" /><path d="M15.5 7.5l3 3L22 7l-3-3" />
    </svg>
  );
}

function IconBilling() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
      <line x1="1" y1="10" x2="23" y2="10" />
    </svg>
  );
}

function IconSettings() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  );
}

function IconCouncils() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  );
}

function IconGift() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 12 20 22 4 22 4 12" />
      <rect x="2" y="7" width="20" height="5" />
      <line x1="12" y1="22" x2="12" y2="7" />
      <path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z" />
      <path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z" />
    </svg>
  );
}

function IconEdit() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
    </svg>
  );
}

function IconTrash() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    </svg>
  );
}

function IconFolder() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
    </svg>
  );
}

function IconChevron({ open }) {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"
      style={{ transform: open ? 'rotate(90deg)' : 'none', transition: 'transform .15s' }}>
      <polyline points="9 18 15 12 9 6" />
    </svg>
  );
}

/* ─── Provider color by first word of model id ───────────────────────────── */
const PROVIDER_COLORS = {
  anthropic: '#d97757',
  openai: '#6a9bcc',
  google: '#c9a227',
  'x-ai': '#c0ff00',
  xai: '#c0ff00',
  mistralai: '#b0aea5',
  deepseek: '#6a9bcc',
  meta: '#b0aea5',
  qwen: '#c9a227',
  perplexity: '#6a9bcc',
};

function providerColor(councilName = '') {
  const key = councilName.toLowerCase().split(/[\s/-]/)[0];
  return PROVIDER_COLORS[key] || '#b0aea5';
}

/* ─── Sidebar ────────────────────────────────────────────────────────────── */
export default function Sidebar({
  conversations,
  folders = [],
  folderLimit = 10,
  onCreateFolder,
  onRenameFolder,
  onDeleteFolder,
  onRenameConversation,
  onMoveConversation,
  currentConversationId,
  onSelectConversation,
  onNewConversation,
  onLogout,
  councils = [],
  activeCouncilId,
  onCouncilChange,
  isOpen = false,
  onClose,
}) {
  const navigate = useNavigate();
  const location = useLocation();

  // Close the mobile drawer, then run a navigation/selection action.
  const navAndClose = (fn) => { fn(); onClose?.(); };
  const [credits, setCredits] = useState(null);
  const [subscription, setSubscription] = useState(null);
  const [user, setUser] = useState(null);
  const [isAdmin, setIsAdmin] = useState(false);

  // Folder/conversation organise UI state.
  const [collapsed, setCollapsed] = useState({});            // { [folderId]: true }
  const [editingConvId, setEditingConvId] = useState(null);  // conversation being renamed
  const [convDraft, setConvDraft] = useState('');
  const [moveMenuFor, setMoveMenuFor] = useState(null);      // conversation id with open move menu
  const [editingFolderId, setEditingFolderId] = useState(null);
  const [folderDraft, setFolderDraft] = useState('');
  const [creatingFolder, setCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');
  const [folderError, setFolderError] = useState('');

  const toggleCollapsed = (id) => setCollapsed(c => ({ ...c, [id]: !c[id] }));

  const startRenameConv = (conv) => { setMoveMenuFor(null); setEditingConvId(conv.id); setConvDraft(conv.title || ''); };
  const commitRenameConv = async () => {
    const id = editingConvId, title = convDraft.trim();
    setEditingConvId(null);
    if (id && title) { try { await onRenameConversation?.(id, title); } catch { /* keep previous */ } }
  };

  const submitNewFolder = async () => {
    const name = newFolderName.trim();
    if (!name) { setCreatingFolder(false); return; }
    try {
      await onCreateFolder?.(name);
      setNewFolderName(''); setCreatingFolder(false); setFolderError('');
    } catch (err) {
      setFolderError(err?.message || 'Could not create folder.');
    }
  };
  const commitRenameFolder = async () => {
    const id = editingFolderId, name = folderDraft.trim();
    setEditingFolderId(null);
    if (id && name) { try { await onRenameFolder?.(id, name); } catch { /* keep previous */ } }
  };
  const atFolderLimit = folders.length >= folderLimit;

  // Render a single conversation row (used inside folders and the unfiled list).
  const renderConv = (conv) => {
    if (editingConvId === conv.id) {
      return (
        <div key={conv.id} className="sb-conv-item editing">
          <input
            data-testid="sidebar-conv-rename-input"
            className="sb-conv-rename"
            autoFocus
            value={convDraft}
            onChange={(e) => setConvDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') commitRenameConv();
              if (e.key === 'Escape') setEditingConvId(null);
            }}
            onBlur={commitRenameConv}
          />
        </div>
      );
    }
    return (
      <div
        key={conv.id}
        data-testid="sidebar-conv-item"
        className={`sb-conv-item ${conv.id === currentConversationId ? 'active' : ''}`}
        onClick={() => navAndClose(() => { onSelectConversation(conv.id); navigate('/app/chat'); })}
      >
        <div className="sb-conv-main">
          <div className="sb-conv-title">{conv.title || 'New conversation'}</div>
          <div className="sb-conv-meta">{conv.message_count} messages</div>
        </div>
        <div className="sb-conv-actions" onClick={(e) => e.stopPropagation()}>
          <button data-testid="sidebar-conv-rename" className="sb-icon-btn" title="Rename" aria-label="Rename conversation"
            onClick={() => startRenameConv(conv)}><IconEdit /></button>
          <button data-testid="sidebar-conv-move" className="sb-icon-btn" title="Move to folder" aria-label="Move to folder"
            onClick={() => setMoveMenuFor(moveMenuFor === conv.id ? null : conv.id)}><IconFolder /></button>
          {moveMenuFor === conv.id && (
            <div className="sb-move-menu">
              <div className="sb-move-head">Move to…</div>
              {conv.folder_id && (
                <button data-testid="sidebar-move-remove" className="sb-move-opt" onClick={() => { setMoveMenuFor(null); onMoveConversation?.(conv.id, null); }}>
                  Remove from folder
                </button>
              )}
              {folders.filter(f => f.id !== conv.folder_id).map(f => (
                <button key={f.id} data-testid="sidebar-move-target" className="sb-move-opt" onClick={() => { setMoveMenuFor(null); onMoveConversation?.(conv.id, f.id); }}>
                  {f.name}
                </button>
              ))}
              {folders.length === 0 && <div className="sb-move-empty">No folders yet</div>}
            </div>
          )}
        </div>
      </div>
    );
  };

  useEffect(() => {
    api.getCredits().then(setCredits).catch(() => {});
    api.getSubscription().then(setSubscription).catch(() => {});
    api.me().then(setUser).catch(() => {});
    api.isAdmin().then(r => setIsAdmin(!!r?.is_admin)).catch(() => {});
  }, []);

  const isChat = location.pathname.includes('/chat') || location.pathname === '/app';
  const isFusion = location.pathname.includes('/fusion') && !location.pathname.includes('/fusion-admin');
  const isFusionAdmin = location.pathname.includes('/fusion-admin');
  const isCode = location.pathname.includes('/code-review');
  const isCouncils = location.pathname.includes('/councils');
  const isBilling = location.pathname.includes('/billing');
  const isSettings = location.pathname.includes('/settings');
  const isReferrals = location.pathname.includes('/referrals');
  const isApiKeys = location.pathname.includes('/api-keys');
  const isAdminUpdates = location.pathname.includes('/admin/updates');
  const isAdminDashboard = location.pathname.includes('/admin/dashboard');
  const isSupport = location.pathname.includes('/support');

  const handleCouncilClick = (councilId) => {
    onCouncilChange(councilId);
    navigate('/app/chat');
    onClose?.();
  };

  const balanceCents = credits?.balance_cents ?? 0;
  const initials = user?.display_name
    ? user.display_name.split(' ').map(w => w[0]).join('').toUpperCase().slice(0, 2)
    : (user?.email?.[0] ?? '?').toUpperCase();

  const planLabel = subscription?.plan_name ? 'Pay-as-you-go' : null;

  return (
    <aside className={`sb ${isOpen ? 'open' : ''}`}>
      {/* Logo */}
      <div data-testid="sidebar-logo" className="sb-logo" onClick={() => navAndClose(() => navigate('/app/chat'))}>
        <BrandMark size={28} />
        <span className="sb-logo-name">LLM Fusion</span>
      </div>

      <div className="sb-scroll">
        {/* My Councils */}
        <div className="sb-section-label">My Councils</div>
        <div className="sb-council-list">
          {councils.length === 0 && (
            <div className="sb-empty">No councils yet</div>
          )}
          {councils.map(c => {
            const convCount = conversations.filter(cv => cv.council_id === c.id).length;
            const dot = providerColor(c.name);
            return (
              <div
                key={c.id}
                className={`sb-council-item ${activeCouncilId === c.id && isChat ? 'active' : ''}`}
              >
                <button
                  data-testid="sidebar-council-select"
                  className="sb-council-select"
                  onClick={() => handleCouncilClick(c.id)}
                  title={c.name}
                >
                  <span className="sb-council-dot" style={{ background: dot }} />
                  <span className="sb-council-name">{c.name}</span>
                </button>
                {convCount > 0 && <span className="sb-council-count">{convCount}</span>}
                <button
                  data-testid="sidebar-council-edit"
                  className="sb-council-edit"
                  title={`Edit ${c.name}`}
                  aria-label={`Edit ${c.name}`}
                  onClick={(e) => { e.stopPropagation(); navAndClose(() => navigate(`/app/councils/${c.id}/edit`)); }}
                >
                  <IconEdit />
                </button>
              </div>
            );
          })}
          <button data-testid="sidebar-new-council" className="sb-new-council" onClick={() => navAndClose(() => navigate('/app/councils/new'))}>
            <span>+</span> New council
          </button>
        </div>

        {/* Conversation list (when in chat) */}
        {isChat && (
          <>
            <div className="sb-section-label" style={{ marginTop: 12 }}>Conversations</div>
            <button data-testid="sidebar-new-conversation" className="sb-new-conv" onClick={() => navAndClose(() => onNewConversation())}>
              + New conversation
            </button>

            {/* Folders */}
            {folders.map(folder => {
              const open = !collapsed[folder.id];
              const convs = conversations.filter(c => c.folder_id === folder.id);
              return (
                <div key={folder.id} className="sb-folder">
                  <div className="sb-folder-head">
                    {editingFolderId === folder.id ? (
                      <input
                        data-testid="sidebar-folder-rename-input"
                        className="sb-folder-rename"
                        autoFocus
                        value={folderDraft}
                        onChange={(e) => setFolderDraft(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') commitRenameFolder();
                          if (e.key === 'Escape') setEditingFolderId(null);
                        }}
                        onBlur={commitRenameFolder}
                      />
                    ) : (
                      <>
                        <button data-testid="sidebar-folder-toggle" className="sb-folder-toggle" onClick={() => toggleCollapsed(folder.id)} title={open ? 'Collapse' : 'Expand'}>
                          <IconChevron open={open} />
                          <span className="sb-folder-icon"><IconFolder /></span>
                          <span className="sb-folder-name">{folder.name}</span>
                          <span className="sb-folder-count">{convs.length}</span>
                        </button>
                        <div className="sb-folder-actions">
                          <button data-testid="sidebar-folder-rename" className="sb-icon-btn" title="Rename folder" aria-label="Rename folder"
                            onClick={() => { setEditingFolderId(folder.id); setFolderDraft(folder.name); }}><IconEdit /></button>
                          <button data-testid="sidebar-folder-delete" className="sb-icon-btn" title="Delete folder" aria-label="Delete folder"
                            onClick={() => { if (confirm(`Delete folder "${folder.name}"? Conversations inside will be kept and unfiled.`)) onDeleteFolder?.(folder.id); }}><IconTrash /></button>
                        </div>
                      </>
                    )}
                  </div>
                  {open && (
                    <div className="sb-folder-body">
                      {convs.length === 0
                        ? <div className="sb-empty sb-folder-empty">Empty — move chats here</div>
                        : convs.map(renderConv)}
                    </div>
                  )}
                </div>
              );
            })}

            {/* New folder */}
            {creatingFolder ? (
              <input
                data-testid="sidebar-new-folder-input"
                className="sb-folder-rename sb-new-folder-input"
                autoFocus
                placeholder="Folder name"
                value={newFolderName}
                onChange={(e) => { setNewFolderName(e.target.value); setFolderError(''); }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') submitNewFolder();
                  if (e.key === 'Escape') { setCreatingFolder(false); setNewFolderName(''); setFolderError(''); }
                }}
                onBlur={submitNewFolder}
              />
            ) : (
              <button
                data-testid="sidebar-new-folder"
                className="sb-new-folder"
                disabled={atFolderLimit}
                title={atFolderLimit ? `Folder limit reached (${folderLimit})` : 'Create a folder'}
                onClick={() => { setFolderError(''); setCreatingFolder(true); }}
              >
                <IconFolder /> New folder {atFolderLimit ? `(${folders.length}/${folderLimit})` : ''}
              </button>
            )}
            {folderError && <div className="sb-folder-error">{folderError}</div>}

            {/* Unfiled conversations */}
            <div className="sb-conv-list">
              {(() => {
                // Treat a conversation as unfiled if it has no folder OR points at a
                // folder we don't know about (e.g. folders failed to load) — so chats
                // never silently disappear from the sidebar.
                const folderIds = new Set(folders.map(f => f.id));
                const unfiled = conversations.filter(c => !c.folder_id || !folderIds.has(c.folder_id));
                if (conversations.length === 0) return <div className="sb-empty">No conversations yet</div>;
                if (unfiled.length === 0) return null;
                return (
                  <>
                    {folders.length > 0 && <div className="sb-unfiled-label">Unfiled</div>}
                    {unfiled.map(renderConv)}
                  </>
                );
              })()}
            </div>
          </>
        )}

        {/* Account */}
        <div className="sb-section-label" style={{ marginTop: 12 }}>Account</div>
        <nav className="sb-account-nav">
          {[
            { icon: <IconChat />, label: 'Chat', active: isChat, path: '/app/chat' },
            { icon: <IconChat />, label: 'Fusion', active: isFusion, path: '/app/fusion' },
            { icon: <IconCode />, label: 'Code', active: isCode, path: '/app/code-review' },
            { icon: <IconCouncils />, label: 'Councils', active: isCouncils, path: '/app/councils' },
            { icon: <IconKey />, label: 'API Keys', active: isApiKeys, path: '/app/api-keys' },
            { icon: <IconBilling />, label: 'Usage & Billing', active: isBilling, path: '/app/billing' },
            { icon: <IconSettings />, label: 'Settings', active: isSettings, path: '/app/settings' },
            ...(isAdmin ? [
              { icon: <IconChat />, label: 'Fusion Admin', active: isFusionAdmin, path: '/app/fusion-admin' },
              { icon: <IconBilling />, label: 'Dashboard', active: isAdminDashboard, path: '/app/admin/dashboard' },
              { icon: <IconChat />, label: 'Support tickets', active: isSupport, path: '/app/support/tickets' },
              { icon: <IconSettings />, label: 'Product Updates', active: isAdminUpdates, path: '/app/admin/updates' },
            ] : []),
          ].map(item => (
            <button
              key={item.label}
              data-testid="sidebar-nav-item"
              className={`sb-ni ${item.active ? 'active' : ''}`}
              onClick={() => navAndClose(() => navigate(item.path))}
            >
              <span className="sb-ni-icon">{item.icon}</span>
              <span className="sb-ni-label">{item.label}</span>
            </button>
          ))}
        </nav>

        {/* Refer & earn CTA */}
        <button
          data-testid="sidebar-refer-cta"
          className={`sb-refer-cta ${isReferrals ? 'active' : ''}`}
          onClick={() => navAndClose(() => navigate('/app/referrals'))}
        >
          <span className="sb-refer-icon"><IconGift /></span>
          <span className="sb-refer-label">Free 500 credits</span>
        </button>

        {/* Credit balance / usage bar */}
        <div className="sb-usage">
          <div className="sb-usage-row">
            <span className="sb-usage-label">Credit balance</span>
            <span className="sb-usage-val">{balanceCents.toLocaleString('en-US')} credits</span>
          </div>
          <div className="sb-track">
            <div className="sb-track-fill" style={{ width: `${Math.min(100, (balanceCents / 1000))}%` }} />
          </div>
        </div>
      </div>

      {/* User footer */}
      <div className="sb-user">
        <div className="sb-user-avatar">{initials}</div>
        <div className="sb-user-info">
          <div className="sb-user-name">{user?.display_name || user?.email || '…'}</div>
          {planLabel && <div className="sb-user-plan">{planLabel}</div>}
        </div>
        <button data-testid="sidebar-signout" className="sb-signout" onClick={onLogout} title="Sign out">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
            <polyline points="16 17 21 12 16 7" />
            <line x1="21" y1="12" x2="9" y2="12" />
          </svg>
        </button>
      </div>
    </aside>
  );
}

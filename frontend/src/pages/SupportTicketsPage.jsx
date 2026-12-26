import { useEffect, useMemo, useState } from 'react';
import { api, userFacingError } from '../api';
import './SupportTicketsPage.css';

const STATUSES = ['open', 'awaiting_human', 'triaged', 'resolved'];
const CATEGORIES = ['question', 'complaint', 'bug', 'feature'];
const PRIORITIES = ['low', 'normal', 'high'];
const PRIORITY_RANK = { low: 0, normal: 1, high: 2 };

const EMPTY_COUNTS = { open: 0, awaiting_human: 0, triaged: 0, resolved: 0 };

export default function SupportTicketsPage() {
  const [tickets, setTickets] = useState([]);
  const [counts, setCounts] = useState(EMPTY_COUNTS);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filterStatus, setFilterStatus] = useState('');
  const [filterCategory, setFilterCategory] = useState('');
  const [selected, setSelected] = useState(null);
  const [updating, setUpdating] = useState(false);
  const [drawerError, setDrawerError] = useState(null);
  const [sort, setSort] = useState({ key: 'updated_at', dir: 'desc' });

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [rows, cnts] = await Promise.all([
        api.listSupportTickets({ status: filterStatus, category: filterCategory }),
        api.supportTicketCounts({ category: filterCategory }).catch(() => null),
      ]);
      setTickets(rows);
      if (cnts) setCounts({ ...EMPTY_COUNTS, ...cnts });
    } catch (err) {
      setError(err.status === 403 ? 'Admin only.' : userFacingError(err, 'Failed to load tickets.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [filterStatus, filterCategory]);

  const refreshCounts = async () => {
    try {
      const cnts = await api.supportTicketCounts({ category: filterCategory });
      setCounts({ ...EMPTY_COUNTS, ...cnts });
    } catch { /* non-critical */ }
  };

  // Optimistic write: apply the change immediately, roll back on failure.
  const applyUpdate = async (id, patch) => {
    if (updating) return;
    setDrawerError(null);
    setUpdating(true);
    const prevTickets = tickets;
    const prevSelected = selected;
    const optimistic = t => (t.id === id ? { ...t, ...patch } : t);
    setTickets(prev => prev.map(optimistic));
    setSelected(s => (s && s.id === id ? { ...s, ...patch } : s));
    try {
      const updated = await api.updateSupportTicket(id, patch);
      setTickets(prev => prev.map(t => (t.id === id ? updated : t)));
      setSelected(s => (s && s.id === id ? updated : s));
      if ('status' in patch) refreshCounts();
    } catch (err) {
      // Roll back to the pre-click state so the UI never lies about persistence.
      setTickets(prevTickets);
      setSelected(prevSelected);
      setDrawerError(userFacingError(err, 'Update failed.'));
    } finally {
      setUpdating(false);
    }
  };

  const openDrawer = t => { setDrawerError(null); setSelected(t); };

  const toggleSort = key => {
    setSort(s => (s.key === key
      ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' }
      : { key, dir: key === 'title' || key === 'category' ? 'asc' : 'desc' }));
  };

  const sortedTickets = useMemo(() => {
    const dir = sort.dir === 'asc' ? 1 : -1;
    const val = (t) => {
      switch (sort.key) {
        case 'priority': return PRIORITY_RANK[t.priority] ?? -1;
        case 'status': return t.status || '';
        case 'category': return t.category || '';
        case 'title': return (t.title || '').toLowerCase();
        case 'updated_at':
        default: return new Date(t.updated_at).getTime() || 0;
      }
    };
    return [...tickets].sort((a, b) => {
      const av = val(a), bv = val(b);
      if (av < bv) return -1 * dir;
      if (av > bv) return 1 * dir;
      return 0;
    });
  }, [tickets, sort]);

  const totalCount = Object.values(counts).reduce((a, b) => a + b, 0);
  const sortArrow = key => (sort.key === key ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : '');

  return (
    <div className="support-tickets-page">
      <div className="stp-header">
        <h1>Support tickets</h1>
        <div className="stp-filters">
          <select data-testid="support-tickets-category-filter" value={filterCategory} onChange={e => setFilterCategory(e.target.value)}>
            <option value="">All categories</option>
            {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
          <button data-testid="support-tickets-refresh" onClick={load}>Refresh</button>
        </div>
      </div>

      {/* Status filter chips with live counts */}
      <div className="stp-chips">
        <button
          data-testid="support-tickets-status-chip-all"
          className={`stp-chip ${filterStatus === '' ? 'active' : ''}`}
          onClick={() => setFilterStatus('')}
        >
          All <span className="stp-chip-count">{totalCount}</span>
        </button>
        {STATUSES.map(s => (
          <button
            key={s}
            data-testid="support-tickets-status-chip"
            className={`stp-chip stp-chip-${s} ${filterStatus === s ? 'active' : ''}`}
            onClick={() => setFilterStatus(s)}
          >
            {s.replace('_', ' ')} <span className="stp-chip-count">{counts[s] ?? 0}</span>
          </button>
        ))}
      </div>

      {error && <div className="stp-error">{error}</div>}

      {loading ? (
        <div className="stp-empty">Loading…</div>
      ) : tickets.length === 0 ? (
        <div className="stp-empty">No tickets match.</div>
      ) : (
        <div className="stp-table-wrap">
          <table className="stp-table">
            <thead>
              <tr>
                <th data-testid="support-tickets-sort-status" className="stp-sortable" onClick={() => toggleSort('status')}>Status{sortArrow('status')}</th>
                <th data-testid="support-tickets-sort-category" className="stp-sortable" onClick={() => toggleSort('category')}>Category{sortArrow('category')}</th>
                <th data-testid="support-tickets-sort-priority" className="stp-sortable" onClick={() => toggleSort('priority')}>Priority{sortArrow('priority')}</th>
                <th data-testid="support-tickets-sort-title" className="stp-sortable" onClick={() => toggleSort('title')}>Title{sortArrow('title')}</th>
                <th data-testid="support-tickets-sort-updated" className="stp-sortable" onClick={() => toggleSort('updated_at')}>Updated{sortArrow('updated_at')}</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {sortedTickets.map(t => (
                <tr key={t.id} className={selected?.id === t.id ? 'selected' : ''}>
                  <td><StatusBadge status={t.status} /></td>
                  <td>{t.category}</td>
                  <td><PriorityBadge priority={t.priority} /></td>
                  <td className="stp-title-cell">{t.title}</td>
                  <td>{new Date(t.updated_at).toLocaleString()}</td>
                  <td>
                    <button data-testid="support-tickets-view" onClick={() => openDrawer(t)}>View</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selected && (
        <div className="stp-drawer-overlay" onClick={() => setSelected(null)}>
          <div className="stp-drawer" onClick={e => e.stopPropagation()}>
            <div className="stp-drawer-header">
              <div>
                <h2>{selected.title}</h2>
                <div className="stp-drawer-meta">
                  ticket {selected.id.slice(0, 8)}… · updated {new Date(selected.updated_at).toLocaleString()}
                </div>
              </div>
              <button data-testid="support-tickets-drawer-close" onClick={() => setSelected(null)} aria-label="Close">×</button>
            </div>

            <div className="stp-drawer-controls">
              <div className="stp-control">
                <label>Status</label>
                <div className="stp-status-btns">
                  {STATUSES.map(s => (
                    <button
                      key={s}
                      data-testid="support-tickets-status-btn"
                      className={`stp-status-btn ${selected.status === s ? 'active' : ''}`}
                      disabled={updating || selected.status === s}
                      onClick={() => applyUpdate(selected.id, { status: s })}
                    >
                      {s.replace('_', ' ')}
                    </button>
                  ))}
                </div>
              </div>
              <div className="stp-control-row">
                <div className="stp-control">
                  <label htmlFor="stp-priority">Priority</label>
                  <select
                    data-testid="support-tickets-priority-select"
                    id="stp-priority"
                    value={selected.priority}
                    disabled={updating}
                    onChange={e => applyUpdate(selected.id, { priority: e.target.value })}
                  >
                    {PRIORITIES.map(p => <option key={p} value={p}>{p}</option>)}
                  </select>
                </div>
                <div className="stp-control">
                  <label htmlFor="stp-category">Category</label>
                  <select
                    data-testid="support-tickets-drawer-category-select"
                    id="stp-category"
                    value={selected.category}
                    disabled={updating}
                    onChange={e => applyUpdate(selected.id, { category: e.target.value })}
                  >
                    {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
              </div>
              {drawerError && <div className="stp-drawer-error">{drawerError}</div>}
            </div>

            <div className="stp-transcript">
              {(selected.transcript || []).map((m, i) => (
                <div key={i} className={`stp-msg ${m.role}`}>
                  <div className="stp-msg-role">{m.role === 'user' ? 'User' : 'Alex'}</div>
                  <div className="stp-msg-content">{m.content}</div>
                  {!!m.attachments?.length && (
                    <div className="stp-msg-att">{m.attachments.length} attachment(s)</div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }) {
  return <span className={`stp-badge stp-badge-${status}`}>{status}</span>;
}

function PriorityBadge({ priority }) {
  return <span className={`stp-prio stp-prio-${priority}`}>{priority}</span>;
}

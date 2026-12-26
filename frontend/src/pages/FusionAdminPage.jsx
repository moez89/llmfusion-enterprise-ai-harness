import { Fragment, useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import './FusionAdminPage.css';

// Operator console for the Fusion gateway, driven through the
// session-gated proxy (/api/fusion/admin/*). The gateway key never reaches
// the browser; access is limited to ADMIN_EMAILS.

const AUDIT_PAGE = 50;

function fmtCounts(counts) {
  const entries = Object.entries(counts || {}).filter(([, n]) => n);
  if (entries.length === 0) return '—';
  return entries.map(([k, n]) => `${k}×${n}`).join(' ');
}

function fmtTime(ts) {
  if (!ts) return '';
  const d = typeof ts === 'number' ? new Date(ts * 1000) : new Date(ts);
  return Number.isNaN(d.getTime()) ? String(ts) : d.toISOString().replace('T', ' ').slice(0, 19);
}

// Markdown rendering for the error-log copy buttons: heading = issue title,
// the fields as a list, and the exception summary in a fenced block.
function issueMarkdown(issue, detail) {
  const lines = [
    `## ${issue.title || '(untitled)'}`,
    '',
    `- culprit: ${issue.culprit || '—'}`,
    `- level: ${issue.level || '—'}`,
    `- events: ${issue.count ?? 0}`,
    `- last seen: ${issue.lastSeen || '—'}`,
  ];
  if (issue.permalink) lines.push(`- link: ${issue.permalink}`);
  const summary = (detail && detail.event) || null;
  if (summary) {
    const block = (summary.exception || []).map(x => {
      const frames = (x.frames || [])
        .map(f => `    at ${f.function || '?'} (${f.filename || '?'}:${f.lineno ?? '?'})`)
        .join('\n');
      return `${x.type || 'Error'}: ${x.value || ''}${frames ? `\n${frames}` : ''}`;
    }).join('\n\n') || summary.message || '';
    if (block) lines.push('', '```', block, '```');
  }
  return lines.join('\n');
}

export default function FusionAdminPage() {
  const [audit, setAudit] = useState(null);
  const [usage, setUsage] = useState([]);
  const [vault, setVault] = useState([]);
  const [orgs, setOrgs] = useState([]);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [newOrg, setNewOrg] = useState('');
  const [newOrgName, setNewOrgName] = useState('');
  const [busy, setBusy] = useState(false);
  const [errorLog, setErrorLog] = useState(null);      // {configured, issues[]}
  const [details, setDetails] = useState({});          // issue id -> detail
  const [expanded, setExpanded] = useState(null);      // issue id
  const [copied, setCopied] = useState('');            // issue id | 'all'
  const [auditRows, setAuditRows] = useState([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditPage, setAuditPage] = useState(0);       // 0 = newest page

  const loadAuditPage = useCallback(async (page) => {
    // The gateway orders by seq ascending, so count the window back from the
    // newest row to show newest-first without pulling the whole chain.
    const head = await api.fusionAdmin('audit/export?limit=1&offset=0');
    const total = head.total || 0;
    setAuditTotal(total);
    const limit = Math.min(AUDIT_PAGE, Math.max(0, total - AUDIT_PAGE * page));
    if (limit <= 0) { setAuditRows([]); return; }
    const offset = Math.max(0, total - AUDIT_PAGE * page - limit);
    const r = await api.fusionAdmin(`audit/export?limit=${limit}&offset=${offset}`);
    setAuditRows([...(r.rows || [])].reverse());
  }, []);

  const load = useCallback(async () => {
    setError('');
    try {
      const [a, u, v, o] = await Promise.all([
        api.fusionAdmin('audit/status'),
        api.fusionAdmin('usage'),
        api.fusionAdmin('vault/stats'),
        api.fusionAdmin('orgs'),
      ]);
      setAudit(a);
      setUsage(u.orgs || []);
      setVault(v.sessions || []);
      setOrgs(o.orgs || []);
    } catch (e) {
      setError(e.message || 'Failed to load Fusion admin data');
    }
    // Error log + audit rows load independently: an unconfigured Sentry or an
    // empty chain must not blank the rest of the console.
    try {
      setErrorLog(await api.fusionAdmin('errors'));
    } catch {
      setErrorLog({ configured: false, unavailable: true, issues: [] });
    }
    try {
      await loadAuditPage(0);
      setAuditPage(0);
    } catch { /* audit table stays empty; chain card still shows status */ }
  }, [loadAuditPage]);

  useEffect(() => { load(); }, [load]);

  async function gotoAuditPage(page) {
    try {
      await loadAuditPage(page);
      setAuditPage(page);
    } catch (e) {
      setError(e.message || 'Failed to load audit rows');
    }
  }

  async function toggleIssue(id) {
    if (expanded === id) { setExpanded(null); return; }
    setExpanded(id);
    if (!details[id]) {
      try {
        const d = await api.fusionAdmin(`errors/${id}`);
        setDetails(prev => ({ ...prev, [id]: d }));
      } catch { /* detail is best-effort; the row still shows its summary */ }
    }
  }

  async function copyMarkdown(text, flag) {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(flag);
      setTimeout(() => setCopied(''), 1800);
    } catch { /* clipboard blocked — the operator can still read the row */ }
  }

  async function run(fn, okMsg) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const out = await fn();
      setNotice(okMsg || 'Done');
      if (out && out.gateway_key) {
        // create + rotate return the full key exactly once
        window.prompt('Gateway key (shown once — copy into the customer config):', out.gateway_key);
      }
      await load();
    } catch (e) {
      setError(e.message || 'Action failed');
    } finally {
      setBusy(false);
    }
  }

  async function exportAudit() {
    try {
      const r = await api.fusionAdmin('audit/export?limit=5000');
      const blob = new Blob([JSON.stringify(r, null, 2)], { type: 'application/json' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'fusion-audit-export.json';
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setError(e.message || 'Export failed');
    }
  }

  return (
    <div className="fa-page">
      <div className="fa-head">
        <h1>Fusion Admin</h1>
        <span className="fa-sub">audit chain · usage · vault · orgs · BYOK</span>
        <button data-testid="fusion-admin-refresh" className="fa-btn" onClick={load} disabled={busy}>Refresh</button>
        <button data-testid="fusion-admin-export-audit" className="fa-btn ghost" onClick={exportAudit} disabled={busy}>Export audit</button>
      </div>

      {error && <div className="fa-error">{error}</div>}
      {notice && <div className="fa-notice">{notice}</div>}

      <div className="fa-grid">
        <section className="fa-card">
          <h2>Audit chain</h2>
          {audit ? (
            <dl className="fa-kv">
              <dt>store</dt><dd>{audit.store}</dd>
              <dt>rows</dt><dd>{audit.rows}</dd>
              <dt>chain valid</dt>
              <dd className={audit.valid ? 'ok' : 'bad'}>
                {audit.valid ? 'yes (full recompute)' : `NO — first bad seq ${audit.first_bad_seq}`}
              </dd>
              <dt>verified rows</dt><dd>{audit.verified_rows ?? audit.rows}</dd>
              <dt>head</dt><dd className="mono">{(audit.head || '').slice(0, 24)}…</dd>
            </dl>
          ) : <p className="fa-muted">loading…</p>}
        </section>

        <section className="fa-card wide">
          <h2>Error logs (Sentry)</h2>
          {!errorLog && <p className="fa-muted">loading…</p>}
          {errorLog && !errorLog.configured && (
            <p className="fa-muted">
              Sentry is not configured on this deployment. Set
              {' '}<code>SENTRY_API_TOKEN</code> and <code>SENTRY_ORG_SLUG</code>
              {' '}(optionally <code>SENTRY_PROJECT_SLUG</code>) to browse
              unresolved issues here.
            </p>
          )}
          {errorLog && errorLog.configured && (
            <>
              <div className="fa-row">
                <button
                  data-testid="fusion-admin-copy-all-md"
                  className="fa-btn ghost"
                  onClick={() => copyMarkdown(
                    (errorLog.issues || [])
                      .map(i => issueMarkdown(i, details[i.id]))
                      .join('\n\n'),
                    'all',
                  )}
                  disabled={(errorLog.issues || []).length === 0}
                >
                  {copied === 'all' ? 'Copied!' : 'Copy all as Markdown'}
                </button>
              </div>
              <table className="fa-table">
                <thead>
                  <tr>
                    <th>title</th><th>culprit</th><th>level</th>
                    <th>count</th><th>last seen</th><th></th>
                  </tr>
                </thead>
                <tbody>
                  {(errorLog.issues || []).map(i => (
                    <Fragment key={i.id}>
                      <tr>
                        <td>
                          <button data-testid="fusion-admin-issue-toggle" className="fa-link" onClick={() => toggleIssue(i.id)}>
                            {expanded === i.id ? '▾ ' : '▸ '}{i.title}
                          </button>
                        </td>
                        <td className="mono">{i.culprit || '—'}</td>
                        <td>{i.level || '—'}</td>
                        <td>{i.count}</td>
                        <td>{i.lastSeen || '—'}</td>
                        <td>
                          <button
                            data-testid="fusion-admin-issue-copy-md"
                            className="fa-btn ghost"
                            onClick={() => copyMarkdown(issueMarkdown(i, details[i.id]), i.id)}
                          >
                            {copied === i.id ? 'Copied!' : 'Copy as Markdown'}
                          </button>
                        </td>
                      </tr>
                      {expanded === i.id && (
                        <tr>
                          <td colSpan="6">
                            <div className="fa-muted">{i.type} {i.value}</div>
                            <pre className="fa-pre">
                              {(((details[i.id] || {}).event || {}).exception || [])
                                .map(x => `${x.type}: ${x.value}`).join('\n')
                                || ((details[i.id] || {}).event || {}).message
                                || 'no exception summary'}
                            </pre>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  ))}
                  {(errorLog.issues || []).length === 0 && (
                    <tr><td colSpan="6" className="fa-muted">no unresolved issues</td></tr>
                  )}
                </tbody>
              </table>
            </>
          )}
        </section>

        <section className="fa-card wide">
          <h2>Recent anonymization activity</h2>
          <table className="fa-table">
            <thead>
              <tr>
                <th>time</th><th>org</th><th>user</th><th>spec/model</th>
                <th>direction</th><th>entities</th><th>seq</th>
              </tr>
            </thead>
            <tbody>
              {auditRows.map((r, idx) => (
                <tr key={r.hash || `${r.seq}-${idx}`}>
                  <td className="mono">{fmtTime(r.ts)}</td>
                  <td>{r.org_id || '—'}</td>
                  <td className="mono">{r.user_id || '—'}</td>
                  <td>{r.model}</td>
                  <td>{r.direction}</td>
                  <td className="mono">{fmtCounts(r.entity_counts)}</td>
                  <td>{r.seq ?? '—'}</td>
                </tr>
              ))}
              {auditRows.length === 0 && (
                <tr><td colSpan="7" className="fa-muted">no audit rows yet</td></tr>
              )}
            </tbody>
          </table>
          <div className="fa-row fa-pager">
            <button
              data-testid="fusion-admin-audit-older"
              className="fa-btn ghost"
              disabled={busy || (auditPage + 1) * AUDIT_PAGE >= auditTotal}
              onClick={() => gotoAuditPage(auditPage + 1)}
            >
              ← older
            </button>
            <button
              data-testid="fusion-admin-audit-newer"
              className="fa-btn ghost"
              disabled={busy || auditPage === 0}
              onClick={() => gotoAuditPage(auditPage - 1)}
            >
              newer →
            </button>
            <span className="fa-muted">
              {auditTotal === 0 ? '0 rows' : `rows ${Math.max(0, auditTotal - (auditPage + 1) * AUDIT_PAGE) + 1}–${auditTotal - auditPage * AUDIT_PAGE} of ${auditTotal}`}
            </span>
          </div>
        </section>

        <section className="fa-card">
          <h2>Usage by org (PAYG)</h2>
          <table className="fa-table">
            <thead>
              <tr><th>org</th><th>model</th><th>req</th><th>prompt</th><th>completion</th></tr>
            </thead>
            <tbody>
              {usage.map(u => (
                <tr key={`${u.org_id}-${u.model}`}>
                  <td className="mono">{u.org_id}</td><td>{u.model}</td>
                  <td>{u.requests}</td><td>{u.prompt_tokens}</td><td>{u.completion_tokens}</td>
                </tr>
              ))}
              {usage.length === 0 && <tr><td colSpan="5" className="fa-muted">no usage yet</td></tr>}
            </tbody>
          </table>
        </section>

        <section className="fa-card">
          <h2>Vault sessions</h2>
          <table className="fa-table">
            <thead><tr><th>session</th><th>tokens</th></tr></thead>
            <tbody>
              {vault.map(v => (
                <tr key={v.session_key}>
                  <td className="mono">{v.session_key}</td><td>{v.tokens}</td>
                </tr>
              ))}
              {vault.length === 0 && <tr><td colSpan="2" className="fa-muted">no sessions</td></tr>}
            </tbody>
          </table>
        </section>

        <section className="fa-card wide">
          <h2>Orgs</h2>
          <div className="fa-row">
            <input
              data-testid="fusion-admin-new-org-id"
              className="fa-input"
              placeholder="org id (e.g. acme)"
              value={newOrg}
              onChange={e => setNewOrg(e.target.value)}
            />
            <input
              data-testid="fusion-admin-new-org-name"
              className="fa-input"
              placeholder="display name"
              value={newOrgName}
              onChange={e => setNewOrgName(e.target.value)}
            />
            <button
              data-testid="fusion-admin-create-org"
              className="fa-btn"
              disabled={busy || !newOrg.trim()}
              onClick={() => run(
                () => api.fusionAdmin('orgs', {
                  method: 'POST',
                  json: { org_id: newOrg.trim(), display_name: newOrgName.trim() },
                }).then(r => {
                  setNewOrg(''); setNewOrgName('');
                  return r;
                }),
                'Org created',
              )}
            >
              Create org
            </button>
          </div>
          <table className="fa-table">
            <thead>
              <tr><th>org</th><th>status</th><th>gateway key</th><th>BYOK</th><th>actions</th></tr>
            </thead>
            <tbody>
              {orgs.map(o => (
                <tr key={o.org_id}>
                  <td>
                    <b>{o.org_id}</b>
                    <div className="fa-muted">{o.display_name}</div>
                  </td>
                  <td>
                    <span className={`fa-pill ${o.enabled ? 'on' : 'off'}`}>
                      {o.enabled ? 'enabled' : 'disabled'}
                    </span>
                  </td>
                  <td className="mono">{o.gateway_key_masked}</td>
                  <td>{o.byok_configured ? 'configured' : 'platform pool'}</td>
                  <td className="fa-actions">
                    <button data-testid="fusion-admin-org-rotate" className="fa-btn ghost" disabled={busy}
                      onClick={() => run(() => api.fusionAdmin(`orgs/${o.org_id}/rotate`, { method: 'POST' }))}>
                      rotate
                    </button>
                    <button data-testid="fusion-admin-org-set-byok" className="fa-btn ghost" disabled={busy}
                      onClick={() => {
                        const k = window.prompt('Provider API key to store encrypted (empty cancels):');
                        if (k) run(() => api.fusionAdmin(`orgs/${o.org_id}/byok`, { method: 'PUT', json: { api_key: k } }), 'BYOK stored');
                      }}>
                      set BYOK
                    </button>
                    <button data-testid="fusion-admin-org-clear-byok" className="fa-btn danger" disabled={busy}
                      onClick={() => {
                        if (window.confirm(`Clear BYOK for ${o.org_id}? Falls back to platform pool.`)) {
                          run(() => api.fusionAdmin(`orgs/${o.org_id}/byok`, { method: 'DELETE' }), 'BYOK cleared');
                        }
                      }}>
                      clear
                    </button>
                    <button data-testid="fusion-admin-org-toggle" className="fa-btn ghost" disabled={busy}
                      onClick={() => run(() => api.fusionAdmin(`orgs/${o.org_id}/${o.enabled ? 'disable' : 'enable'}`, { method: 'POST' }))}>
                      {o.enabled ? 'disable' : 'enable'}
                    </button>
                  </td>
                </tr>
              ))}
              {orgs.length === 0 && <tr><td colSpan="5" className="fa-muted">no orgs yet</td></tr>}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
}

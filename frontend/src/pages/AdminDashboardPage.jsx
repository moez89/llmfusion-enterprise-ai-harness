import { useState, useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import './AdminDashboardPage.css';

function fmt(cents) {
  return `$${(cents / 100).toFixed(2)}`;
}

// Per-call cost lands in USD (model_call_logs.cost_usd); small gateway totals
// need extra precision so sub-cent spend doesn't render as "$0.00".
function usd(dollars) {
  if (dollars == null) return '—';
  return dollars >= 1 ? `$${dollars.toFixed(2)}` : `$${dollars.toFixed(4)}`;
}

// Friendly labels for the upstream gateway names stored in provider_name.
// Keeps the dashboard readable without leaking internal route identifiers.
const PLATFORM_PROVIDER_LABELS = {
  openrouter: 'OpenRouter',
  openai_direct: 'OpenAI (Direct)',
  google_direct: 'Google Gemini (Direct)',
  anthropic_direct: 'Anthropic (Direct)',
  xai_direct: 'xAI (Direct)',
  fireworks_direct: 'Fireworks (Direct)',
  together_direct: 'Together (Direct)',
  cerebras_direct: 'Cerebras (Direct)',
  alibaba_dashscope: 'Alibaba DashScope',
  unknown: 'Unknown',
};

function platformProviderLabel(name) {
  if (!name) return 'Unknown';
  return PLATFORM_PROVIDER_LABELS[name] || titleCase(name.replace(/_/g, ' '));
}

function fmtDate(iso) {
  return new Date(iso).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

function shortModel(model) {
  return model.includes('/') ? model.split('/').slice(1).join('/') : model;
}

function titleCase(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

const RANGE_OPTIONS = [
  { label: '24H', value: 1 },
  { label: '7D', value: 7 },
  { label: '30D', value: 30 },
  { label: '90D', value: 90 },
  { label: 'All', value: null },
];

function Tile({ label, value, sub, detail, onClick }) {
  return (
    <button data-testid="admin-dashboard-tile" className={`tile${detail ? ' tile-active' : ''}`} onClick={onClick} type="button">
      <div className="tile-label">{label}</div>
      <div className="tile-value">{value}</div>
      {sub && <div className="tile-sub">{sub}</div>}
      {onClick && <div className="tile-expand-icon">{'>'}</div>}
    </button>
  );
}

function DrillPanel({ title, onClose, children }) {
  return (
    <div className="drill-overlay" onClick={onClose}>
      <div className="drill-panel" onClick={e => e.stopPropagation()}>
        <div className="drill-header">
          <h3>{title}</h3>
          <button data-testid="admin-dashboard-drill-close" className="drill-close" onClick={onClose}>&times;</button>
        </div>
        <div className="drill-body">{children}</div>
      </div>
    </div>
  );
}

export default function AdminDashboardPage() {
  const [adminCheck, setAdminCheck] = useState({ loading: true, isAdmin: false });
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);   // cold load (no data yet)
  const [refreshing, setRefreshing] = useState(false); // background revalidate
  const [error, setError] = useState('');
  const [days, setDays] = useState(null);
  const [drill, setDrill] = useState(null);

  // Per-range payload cache so flipping between ranges (or re-selecting one) is
  // instant. We still revalidate in the background (stale-while-revalidate) so
  // the numbers stay current without ever blocking on a full round-trip.
  const cacheRef = useRef({});

  useEffect(() => {
    api.isAdmin()
      .then(r => setAdminCheck({ loading: false, isAdmin: !!r.is_admin }))
      .catch(() => setAdminCheck({ loading: false, isAdmin: false }));
  }, []);

  useEffect(() => {
    if (!adminCheck.isAdmin) return;
    refresh();
  }, [adminCheck.isAdmin, days]);

  const refresh = async () => {
    const key = days == null ? 'all' : String(days);
    const cached = cacheRef.current[key];
    setError('');
    if (cached) {
      setData(cached);        // paint immediately from cache
      setRefreshing(true);
    } else {
      setLoading(true);       // cold — show the full-page loader
    }
    try {
      const d = await api.getAdminDashboard(days);
      cacheRef.current[key] = d;
      setData(d);
    } catch (e) {
      if (!cached) setError(e.message || 'Failed to load dashboard');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };
  const busy = loading || refreshing;

  if (adminCheck.loading) return <div className="dash-loading">Checking access...</div>;
  // A dead session is handled globally (RequireAuth redirects to /login), so
  // reaching here means the signed-in user simply isn't an admin. Say so
  // explicitly rather than silently bouncing them to the chat view.
  if (!adminCheck.isAdmin) {
    return (
      <div className="dash-denied">
        <h2>Admin access required</h2>
        <p>This dashboard is only available to administrators.</p>
        <Link data-testid="admin-dashboard-back-to-chat" to="/app/chat" className="dash-denied-link">← Back to chat</Link>
      </div>
    );
  }
  if (loading && !data) return <div className="dash-loading">Loading dashboard...</div>;

  const { summary, financials, signups, model_breakdown, provider_breakdown, platform_breakdown, gateway_breakdown, daily_cost, recent_activity, top_users, model_health } = data || {};
  const gateways = gateway_breakdown || [];
  const gatewayTotalUsd = gateways.reduce((acc, g) => acc + (g.total_cost_usd || 0), 0);
  const maxDailyCost = Math.max(1, ...(daily_cost || []).map(d => d.total_cost_cents));
  const rangeLabel = days
    ? (days === 1 ? 'Last 24 hours' : `Last ${days} days`)
    : 'All time';

  // Sort key for the model-health table — defaults to total call count.
  const mhPerModel = (model_health?.per_model || []);
  const mhPerStage = (model_health?.per_stage || []);
  const mhRecentFailures = (model_health?.recent_failures || []);
  const mhSummary = model_health?.summary || {};

  return (
    <div className="admin-dashboard">
      {/* ── Top bar: title + filter ──────────────────────────── */}
      <div className="dash-topbar">
        <div>
          <h2>Activity Dashboard</h2>
          <p className="dash-subtitle">Platform-wide usage, cost, and activity overview.</p>
        </div>
        <div className="dash-controls">
          <div className="range-picker">
            {RANGE_OPTIONS.map(opt => (
              <button
                key={opt.label}
                data-testid="admin-dashboard-range-btn"
                className={`range-btn${days === opt.value ? ' active' : ''}`}
                onClick={() => setDays(opt.value)}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <button data-testid="admin-dashboard-refresh" className="dash-refresh-btn" onClick={refresh} disabled={busy}>
            {busy ? 'Refreshing…' : 'Refresh'}
          </button>
          {refreshing && <span className="dash-updating" aria-live="polite">Updating…</span>}
        </div>
      </div>

      {error && <div className="dash-error">{error}</div>}

      {data && (
        <>
          {/* ── Row 1: KPI tiles ──────────────────────────────────── */}
          <div className="tile-row tile-row-4">
            <Tile
              label="Total Queries"
              value={summary.total_queries.toLocaleString()}
              sub={rangeLabel}
              onClick={() => setDrill('queries')}
            />
            <Tile
              label="Total Billed"
              value={fmt(summary.total_cost_cents)}
              sub="Credits charged"
              onClick={() => setDrill('billing')}
            />
            <Tile
              label="Active Users"
              value={summary.active_users}
              sub={rangeLabel}
              onClick={() => setDrill('users')}
            />
            <Tile
              label="Queries Today"
              value={summary.queries_today}
              sub="Since midnight UTC"
            />
          </div>

          {/* ── Row 2: Financials + Signups ──────────────────────── */}
          <div className="tile-row tile-row-2">
            <div className="tile-group">
              <div className="tile-group-label">Financials</div>
              <div className="tile-row tile-row-inner">
                <Tile
                  label="Revenue"
                  value={fmt(financials.revenue_cents)}
                  sub="Stripe top-ups"
                />
                <Tile
                  label="Provider Cost"
                  value={fmt(financials.provider_cost_cents)}
                  sub="Paid to OpenRouter"
                />
                <Tile
                  label="Free Credits"
                  value={fmt(financials.free_credits_cents)}
                  sub={`Signup: ${fmt(financials.signup_credits_cents)} / Referral: ${fmt(financials.referral_credits_cents)}`}
                  onClick={() => setDrill('credits')}
                />
                <Tile
                  label="Gross Margin"
                  value={financials.revenue_cents > 0
                    ? `${Math.round(((financials.revenue_cents - financials.provider_cost_cents) / financials.revenue_cents) * 100)}%`
                    : '—'}
                  sub="Revenue - provider cost"
                />
              </div>
            </div>
            <div className="tile-group">
              <div className="tile-group-label">User Signups</div>
              <div className="tile-row tile-row-inner">
                <Tile
                  label="Total Users"
                  value={signups.total}
                  sub="Excl. admin accounts"
                />
                <Tile
                  label={days ? (days === 1 ? 'Last 24H' : `Last ${days}D`) : 'All Time'}
                  value={signups.in_range}
                  sub="Real signups"
                />
              </div>
            </div>
          </div>

          {/* ── Row 3: Charts side by side ──────────────────────── */}
          <div className="tile-row tile-row-3">
            <div data-testid="admin-dashboard-panel-daily" className="tile-panel" onClick={() => setDrill('daily')}>
              <div className="panel-header">
                <span className="panel-title">Daily Cost</span>
                <span className="panel-hint">Click to expand</span>
              </div>
              {daily_cost.length === 0 ? (
                <div className="dash-empty">No data in this range.</div>
              ) : (
                <div className="daily-chart">
                  {daily_cost.map(d => (
                    <div key={d.date} className="daily-chart-col">
                      <div
                        className="daily-chart-bar"
                        style={{ height: `${Math.max(2, (d.total_cost_cents / maxDailyCost) * 100)}%` }}
                      >
                        <div className="daily-chart-tooltip">
                          {d.date}: {fmt(d.total_cost_cents)} ({d.query_count} queries)
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div data-testid="admin-dashboard-panel-providers" className="tile-panel" onClick={() => setDrill('providers')}>
              <div className="panel-header">
                <span className="panel-title">Cost by Provider</span>
                <span className="panel-hint">Click to expand</span>
              </div>
              {provider_breakdown.length === 0 ? (
                <div className="dash-empty">No data yet.</div>
              ) : (
                <div className="provider-bars">
                  {provider_breakdown.map(p => {
                    const maxCost = provider_breakdown[0]?.total_cost_cents || 1;
                    return (
                      <div key={p.provider} className="pbar-row">
                        <span className="pbar-label">{titleCase(p.provider)}</span>
                        <div className="pbar-track">
                          <div className="pbar-fill" style={{ width: `${(p.total_cost_cents / maxCost) * 100}%` }} />
                        </div>
                        <span className="pbar-val">{fmt(p.total_cost_cents)}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div data-testid="admin-dashboard-panel-platforms" className="tile-panel" onClick={() => setDrill('platforms')}>
              <div className="panel-header">
                <span className="panel-title">Cost by Platform</span>
                <span className="panel-hint">Click to expand</span>
              </div>
              {platform_breakdown.length === 0 ? (
                <div className="dash-empty">No data yet.</div>
              ) : (
                <div className="provider-bars">
                  {platform_breakdown.map(p => {
                    const maxCost = platform_breakdown[0]?.total_cost_cents || 1;
                    return (
                      <div key={p.platform} className="pbar-row">
                        <span className="pbar-label">{titleCase(p.platform)}</span>
                        <div className="pbar-track">
                          <div className="pbar-fill pbar-fill-platform" style={{ width: `${(p.total_cost_cents / maxCost) * 100}%` }} />
                        </div>
                        <span className="pbar-val">{fmt(p.total_cost_cents)}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* ── Cost by platform provider (upstream gateway) ──────── */}
          <div className="tile-row tile-row-1">
            <div data-testid="admin-dashboard-panel-gateways" className="tile-panel" onClick={() => setDrill('gateways')}>
              <div className="panel-header">
                <span className="panel-title">Cost by Platform Provider</span>
                <span className="panel-hint">Click to expand</span>
              </div>
              <p className="panel-note">
                Upstream API spend per integration — OpenRouter vs the direct
                provider platforms (Google Gemini, OpenAI, …). Pre-markup cost
                paid to each gateway, aggregated across every model used there.
              </p>
              {gateways.length === 0 ? (
                <div className="dash-empty">No platform cost recorded in this range.</div>
              ) : (
                <div className="provider-bars">
                  {gateways.map(g => {
                    const maxCost = gateways[0]?.total_cost_usd || 1;
                    return (
                      <div key={g.provider_name} className="pbar-row">
                        <span className="pbar-label pbar-label-wide">{platformProviderLabel(g.provider_name)}</span>
                        <div className="pbar-track">
                          <div
                            className="pbar-fill pbar-fill-gateway"
                            style={{ width: `${(g.total_cost_usd / maxCost) * 100}%` }}
                          />
                        </div>
                        <span className="pbar-val">{usd(g.total_cost_usd)}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* ── Section: Model operational health ────────────── */}
          {model_health && (
            <div className="model-health-section">
              <div className="section-header">
                <h3>Model Operational Health</h3>
                <p className="section-subtitle">
                  Per-model latency, success rate, and cost from each individual
                  LLM call. Surfaces silent failures that don't show up in query-level totals.
                </p>
              </div>

              {/* KPI tiles for overall LLM-call health */}
              <div className="tile-row tile-row-4">
                <Tile
                  label="LLM Calls"
                  value={(mhSummary.total_calls || 0).toLocaleString()}
                  sub={rangeLabel}
                />
                <Tile
                  label="Failures"
                  value={(mhSummary.failures || 0).toLocaleString()}
                  sub={mhSummary.failures
                    ? `${(((mhSummary.failures || 0) / (mhSummary.total_calls || 1)) * 100).toFixed(2)}% of calls`
                    : 'All calls succeeded'}
                  onClick={mhRecentFailures.length ? () => setDrill('failures') : undefined}
                />
                <Tile
                  label="Success Rate"
                  value={mhSummary.success_rate != null
                    ? `${(mhSummary.success_rate * 100).toFixed(2)}%`
                    : '—'}
                  sub="Successful / total"
                />
                <Tile
                  label="Avg Latency"
                  value={mhSummary.avg_latency_ms != null
                    ? `${mhSummary.avg_latency_ms.toLocaleString()} ms`
                    : '—'}
                  sub="Success calls only"
                />
              </div>

              {/* Per-model table + per-stage panel side by side */}
              <div className="tile-row tile-row-2">
                <div className="tile-panel mh-models-panel">
                  <div className="panel-header">
                    <span className="panel-title">Per-Model Performance</span>
                    <span className="panel-hint">
                      {mhPerModel.length} model{mhPerModel.length === 1 ? '' : 's'} called
                    </span>
                  </div>
                  {mhPerModel.length === 0 ? (
                    <div className="dash-empty">No model calls in this range.</div>
                  ) : (
                    <div className="mh-table-wrap">
                      <table className="dash-table mh-table">
                        <thead>
                          <tr>
                            <th>Model</th>
                            <th className="right">Calls</th>
                            <th className="right">Success</th>
                            <th className="right">P50 Lat</th>
                            <th className="right">P95 Lat</th>
                            <th className="right">P50 TTFT</th>
                            <th className="right">Cost</th>
                            <th>Last Failure</th>
                          </tr>
                        </thead>
                        <tbody>
                          {mhPerModel.map(m => {
                            const rate = m.success_rate != null ? m.success_rate * 100 : null;
                            const rateClass = rate == null ? '' :
                              rate >= 99 ? 'mh-rate-good' :
                              rate >= 95 ? 'mh-rate-ok'   :
                                           'mh-rate-bad';
                            return (
                              <tr key={`${m.model_slug}|${m.provider_name || ''}`}>
                                <td>
                                  <span className="mono">{shortModel(m.model_slug)}</span>
                                  {m.provider_name && (
                                    <span className="mh-provider-tag">via {m.provider_name}</span>
                                  )}
                                </td>
                                <td className="right mono">{m.total.toLocaleString()}</td>
                                <td className={`right mono ${rateClass}`}>
                                  {rate != null ? `${rate.toFixed(1)}%` : '—'}
                                </td>
                                <td className="right mono">
                                  {m.p50_latency_ms != null ? `${m.p50_latency_ms.toLocaleString()}` : '—'}
                                </td>
                                <td className="right mono">
                                  {m.p95_latency_ms != null ? `${m.p95_latency_ms.toLocaleString()}` : '—'}
                                </td>
                                <td className="right mono">
                                  {m.p50_ttft_ms != null ? `${m.p50_ttft_ms.toLocaleString()}` : '—'}
                                </td>
                                <td className="right mono">${m.total_cost_usd.toFixed(4)}</td>
                                <td className="mh-last-failure">
                                  {m.last_failure_at
                                    ? <span title={m.last_failure_at}>{fmtDate(m.last_failure_at)}</span>
                                    : <span className="mh-no-failure">—</span>}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="tile-panel mh-stages-panel">
                  <div className="panel-header">
                    <span className="panel-title">By Pipeline Stage</span>
                    <span className="panel-hint">Where time goes</span>
                  </div>
                  {mhPerStage.length === 0 ? (
                    <div className="dash-empty">No data yet.</div>
                  ) : (
                    <table className="dash-table">
                      <thead>
                        <tr>
                          <th>Stage</th>
                          <th className="right">Calls</th>
                          <th className="right">Fails</th>
                          <th className="right">Avg Lat</th>
                          <th className="right">Cost</th>
                        </tr>
                      </thead>
                      <tbody>
                        {mhPerStage.map(s => (
                          <tr key={s.stage}>
                            <td className="mono">{s.stage}</td>
                            <td className="right mono">{s.total.toLocaleString()}</td>
                            <td className={`right mono ${s.failures ? 'mh-rate-bad' : ''}`}>
                              {s.failures}
                            </td>
                            <td className="right mono">
                              {s.avg_latency_ms != null ? `${s.avg_latency_ms.toLocaleString()}` : '—'}
                            </td>
                            <td className="right mono">${s.total_cost_usd.toFixed(4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              </div>

              {/* Recent failures — only shown when there are any */}
              {mhRecentFailures.length > 0 && (
                <div data-testid="admin-dashboard-panel-failures" className="tile-panel" onClick={() => setDrill('failures')}>
                  <div className="panel-header">
                    <span className="panel-title">Recent Failures</span>
                    <span className="panel-hint">Click to expand · last 20</span>
                  </div>
                  <table className="dash-table">
                    <thead>
                      <tr>
                        <th>Time</th>
                        <th>Stage</th>
                        <th>Model</th>
                        <th>Error</th>
                      </tr>
                    </thead>
                    <tbody>
                      {mhRecentFailures.slice(0, 5).map((f, i) => (
                        <tr key={i}>
                          <td style={{ whiteSpace: 'nowrap' }}>{fmtDate(f.created_at)}</td>
                          <td className="mono">{f.stage || '—'}</td>
                          <td className="mono">{shortModel(f.model_slug)}</td>
                          <td className="mono mh-error" title={f.error_message}>
                            {f.error_class}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* ── Row 4: Top Users + Recent Activity ────────────── */}
          <div className="tile-row tile-row-2">
            <div data-testid="admin-dashboard-panel-users" className="tile-panel" onClick={() => setDrill('users')}>
              <div className="panel-header">
                <span className="panel-title">Top Users</span>
                <span className="panel-hint">Click to expand</span>
              </div>
              {top_users.length === 0 ? (
                <div className="dash-empty">No data yet.</div>
              ) : (
                <table className="dash-table">
                  <thead>
                    <tr><th>User</th><th className="right">Spend</th></tr>
                  </thead>
                  <tbody>
                    {top_users.slice(0, 5).map(u => (
                      <tr key={u.user_id}>
                        <td className="mono">{u.email}</td>
                        <td className="right mono">{fmt(u.total_cost_cents)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            <div data-testid="admin-dashboard-panel-activity" className="tile-panel" onClick={() => setDrill('activity')}>
              <div className="panel-header">
                <span className="panel-title">Recent Activity</span>
                <span className="panel-hint">Click to expand</span>
              </div>
              {recent_activity.length === 0 ? (
                <div className="dash-empty">No queries yet.</div>
              ) : (
                <table className="dash-table">
                  <thead>
                    <tr><th>Time</th><th>User</th><th className="right">Cost</th></tr>
                  </thead>
                  <tbody>
                    {recent_activity.slice(0, 5).map(a => (
                      <tr key={a.id}>
                        <td style={{ whiteSpace: 'nowrap' }}>{fmtDate(a.created_at)}</td>
                        <td className="mono">{a.user_email}</td>
                        <td className="right mono">{fmt(a.cost_cents)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>

          {/* ── Drill-down panels ─────────────────────────────── */}
          {drill === 'queries' && (
            <DrillPanel title={`All Queries (${rangeLabel})`} onClose={() => setDrill(null)}>
              <table className="dash-table">
                <thead>
                  <tr><th>Time</th><th>User</th><th>Models</th><th className="right">Cost</th><th>Source</th></tr>
                </thead>
                <tbody>
                  {recent_activity.map(a => (
                    <tr key={a.id}>
                      <td style={{ whiteSpace: 'nowrap' }}>{fmtDate(a.created_at)}</td>
                      <td className="mono">{a.user_email}</td>
                      <td>
                        <div className="model-pills">
                          {a.models_used.map(m => <span key={m} className="model-pill">{shortModel(m)}</span>)}
                        </div>
                      </td>
                      <td className="right mono">{fmt(a.cost_cents)}</td>
                      <td>{a.source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}

          {drill === 'billing' && (
            <DrillPanel title="Billing Breakdown" onClose={() => setDrill(null)}>
              <div className="drill-kpis">
                <div className="drill-kpi"><span className="drill-kpi-label">Total Billed</span><span className="drill-kpi-val">{fmt(summary.total_cost_cents)}</span></div>
                <div className="drill-kpi"><span className="drill-kpi-label">Revenue (Stripe)</span><span className="drill-kpi-val">{fmt(financials.revenue_cents)}</span></div>
                <div className="drill-kpi"><span className="drill-kpi-label">Provider Cost</span><span className="drill-kpi-val">{fmt(financials.provider_cost_cents)}</span></div>
                <div className="drill-kpi"><span className="drill-kpi-label">Free Credits</span><span className="drill-kpi-val">{fmt(financials.free_credits_cents)}</span></div>
              </div>
              <h4>Cost by Model</h4>
              <table className="dash-table">
                <thead><tr><th>Model</th><th className="right">Queries</th><th className="right">Cost</th></tr></thead>
                <tbody>
                  {model_breakdown.map(m => (
                    <tr key={m.model}>
                      <td className="mono">{m.model}</td>
                      <td className="right">{m.query_count.toLocaleString()}</td>
                      <td className="right mono">{fmt(m.total_cost_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}

          {drill === 'users' && (
            <DrillPanel title="Users" onClose={() => setDrill(null)}>
              <table className="dash-table">
                <thead><tr><th>User</th><th className="right">Queries</th><th className="right">Total Spend</th></tr></thead>
                <tbody>
                  {top_users.map(u => (
                    <tr key={u.user_id}>
                      <td className="mono">{u.email}</td>
                      <td className="right">{u.query_count.toLocaleString()}</td>
                      <td className="right mono">{fmt(u.total_cost_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}

          {drill === 'providers' && (
            <DrillPanel title="Provider & Model Breakdown" onClose={() => setDrill(null)}>
              <h4>By Provider</h4>
              <table className="dash-table">
                <thead><tr><th>Provider</th><th className="right">Queries</th><th className="right">API Cost</th></tr></thead>
                <tbody>
                  {provider_breakdown.map(p => (
                    <tr key={p.provider}>
                      <td>{titleCase(p.provider)}</td>
                      <td className="right">{p.query_count.toLocaleString()}</td>
                      <td className="right mono">{fmt(p.total_cost_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h4>By Model</h4>
              <table className="dash-table">
                <thead><tr><th>Model</th><th className="right">Queries</th><th className="right">Cost</th></tr></thead>
                <tbody>
                  {model_breakdown.map(m => (
                    <tr key={m.model}>
                      <td className="mono">{m.model}</td>
                      <td className="right">{m.query_count.toLocaleString()}</td>
                      <td className="right mono">{fmt(m.total_cost_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}

          {drill === 'platforms' && (
            <DrillPanel title="Cost by Platform" onClose={() => setDrill(null)}>
              <table className="dash-table">
                <thead><tr><th>Platform</th><th className="right">Queries</th><th className="right">Cost</th><th className="right">% of Total</th></tr></thead>
                <tbody>
                  {platform_breakdown.map(p => (
                    <tr key={p.platform}>
                      <td>{titleCase(p.platform)}</td>
                      <td className="right">{p.query_count.toLocaleString()}</td>
                      <td className="right mono">{fmt(p.total_cost_cents)}</td>
                      <td className="right mono">
                        {summary.total_cost_cents > 0
                          ? `${Math.round((p.total_cost_cents / summary.total_cost_cents) * 100)}%`
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}

          {drill === 'gateways' && (
            <DrillPanel title={`Cost by Platform Provider (${rangeLabel})`} onClose={() => setDrill(null)}>
              {gateways.length === 0 ? (
                <p className="drill-note">No platform-provider cost recorded in this range.</p>
              ) : (
                <table className="dash-table">
                  <thead>
                    <tr><th>Platform Provider</th><th className="right">LLM Calls</th><th className="right">API Cost</th><th className="right">% of Total</th></tr>
                  </thead>
                  <tbody>
                    {gateways.map(g => (
                      <tr key={g.provider_name}>
                        <td>{platformProviderLabel(g.provider_name)}</td>
                        <td className="right mono">{g.call_count.toLocaleString()}</td>
                        <td className="right mono">${(g.total_cost_usd ?? 0).toFixed(4)}</td>
                        <td className="right mono">
                          {gatewayTotalUsd > 0
                            ? `${Math.round((g.total_cost_usd / gatewayTotalUsd) * 100)}%`
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p className="drill-note">
                Sourced from per-call telemetry (model_call_logs.provider_name) — the
                actual upstream gateway that served each LLM call. “Direct” entries
                bypassed OpenRouter via a native provider integration. Cost is
                pre-markup (what we paid the platform), so it won&apos;t match billed totals.
              </p>
            </DrillPanel>
          )}

          {drill === 'daily' && (
            <DrillPanel title="Daily Cost Detail" onClose={() => setDrill(null)}>
              <div className="daily-chart daily-chart-large">
                {daily_cost.map(d => (
                  <div key={d.date} className="daily-chart-col">
                    <div
                      className="daily-chart-bar"
                      style={{ height: `${Math.max(2, (d.total_cost_cents / maxDailyCost) * 100)}%` }}
                    >
                      <div className="daily-chart-tooltip">
                        {d.date}: {fmt(d.total_cost_cents)} ({d.query_count} queries)
                      </div>
                    </div>
                    <span className="daily-chart-label">
                      {new Date(d.date + 'T00:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                    </span>
                  </div>
                ))}
              </div>
              <table className="dash-table" style={{ marginTop: 16 }}>
                <thead><tr><th>Date</th><th className="right">Queries</th><th className="right">Cost</th></tr></thead>
                <tbody>
                  {[...daily_cost].reverse().map(d => (
                    <tr key={d.date}>
                      <td>{d.date}</td>
                      <td className="right">{d.query_count}</td>
                      <td className="right mono">{fmt(d.total_cost_cents)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}

          {drill === 'credits' && (
            <DrillPanel title="Free Credits Breakdown" onClose={() => setDrill(null)}>
              <div className="drill-kpis">
                <div className="drill-kpi"><span className="drill-kpi-label">Signup Credits</span><span className="drill-kpi-val">{fmt(financials.signup_credits_cents)}</span></div>
                <div className="drill-kpi"><span className="drill-kpi-label">Referral Credits</span><span className="drill-kpi-val">{fmt(financials.referral_credits_cents)}</span></div>
                <div className="drill-kpi"><span className="drill-kpi-label">Total Free</span><span className="drill-kpi-val">{fmt(financials.free_credits_cents)}</span></div>
              </div>
              <p className="drill-note">
                Every new user receives 500 credits ($5.00 value) at signup. Referral rewards
                add 500 credits per successful referral. These are platform costs — not revenue.
              </p>
            </DrillPanel>
          )}

          {drill === 'failures' && (
            <DrillPanel title={`Recent LLM Call Failures (${rangeLabel})`} onClose={() => setDrill(null)}>
              {mhRecentFailures.length === 0 ? (
                <p className="drill-note">No failures recorded in this range. 🎉</p>
              ) : (
                <table className="dash-table">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>User</th>
                      <th>Stage</th>
                      <th>Model</th>
                      <th>Provider</th>
                      <th>Latency</th>
                      <th>Error</th>
                    </tr>
                  </thead>
                  <tbody>
                    {mhRecentFailures.map((f, i) => (
                      <tr key={i}>
                        <td style={{ whiteSpace: 'nowrap' }}>{fmtDate(f.created_at)}</td>
                        <td className="mono">{f.user_email}</td>
                        <td className="mono">{f.stage || '—'}</td>
                        <td className="mono">{shortModel(f.model_slug)}</td>
                        <td className="mono">{f.provider_name || '—'}</td>
                        <td className="right mono">
                          {f.latency_ms != null ? `${f.latency_ms.toLocaleString()} ms` : '—'}
                        </td>
                        <td>
                          <div className="mono mh-error-class">{f.error_class}</div>
                          {f.error_message && (
                            <div className="mh-error-message">{f.error_message}</div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </DrillPanel>
          )}

          {drill === 'activity' && (
            <DrillPanel title={`Recent Activity (${rangeLabel})`} onClose={() => setDrill(null)}>
              <table className="dash-table">
                <thead>
                  <tr><th>Time</th><th>User</th><th>Models</th><th className="right">Cost</th><th>Source</th></tr>
                </thead>
                <tbody>
                  {recent_activity.map(a => (
                    <tr key={a.id}>
                      <td style={{ whiteSpace: 'nowrap' }}>{fmtDate(a.created_at)}</td>
                      <td className="mono">{a.user_email}</td>
                      <td>
                        <div className="model-pills">
                          {a.models_used.map(m => <span key={m} className="model-pill">{shortModel(m)}</span>)}
                        </div>
                      </td>
                      <td className="right mono">{fmt(a.cost_cents)}</td>
                      <td>{a.source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </DrillPanel>
          )}
        </>
      )}
    </div>
  );
}

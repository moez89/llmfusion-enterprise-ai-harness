import { useEffect, useMemo, useState } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { api } from '../api';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';

// ─── Suites ─────────────────────────────────────────────────────────────────
// Column order on the table + chart series order. Keep in sync with the
// editorial explainer cards lower on the page.
const SUITES = [
  { key: 'intelligence_index', label: 'Intelligence', tooltip: 'Artificial Analysis composite' },
  { key: 'gpqa_diamond',       label: 'GPQA Diamond', tooltip: 'PhD-level science' },
  { key: 'math_500',           label: 'MATH-500',     tooltip: 'Competition math' },
  { key: 'livecodebench',      label: 'LiveCodeBench', tooltip: 'Post-cutoff coding' },
  { key: 'mmlu_pro',           label: 'MMLU-Pro',     tooltip: 'Expert reasoning' },
  { key: 'aime_2025',          label: 'AIME 2025',    tooltip: 'Recent unseen math' },
];

const FAQ = [
  {
    q: 'How often are benchmarks updated?',
    a: 'We refresh scores from Artificial Analysis, LiveCodeBench, and lab-published reports weekly. Each row shows a last-updated date so you can spot stale numbers.',
  },
  {
    q: 'Where do the scores come from?',
    a: 'Third-party sources where they exist (Artificial Analysis, LiveCodeBench leaderboards), and lab-published model cards otherwise. We never average vendor charts.',
  },
  {
    q: 'Why is a cell blank?',
    a: 'If a row is blank, the lab has not released a score and the third-party benchmark has not run them yet. We do not fabricate numbers.',
  },
  {
    q: 'How is the Council Ceiling calculated?',
    a: 'For each suite, we take the maximum score across the models you selected. The ceiling represents what the council could know if every member contributed its strongest answer on every question. Actual council answers come from synthesis, not selection — try a real council to see the difference.',
  },
  {
    q: 'Can I run my own benchmark on these models?',
    a: 'Yes. Sign up free, build a custom council of up to 12 models + 1 chairman, and run your own prompts side by side.',
  },
  {
    q: 'Why not trust vendor benchmarks?',
    a: 'Every lab publishes the suites where it wins. The defense is cross-referencing multiple suites and weighting newer, contamination-resistant ones (LiveCodeBench, AIME 2025) higher. A model in the top quartile of three suites is real; a model dominating only one is suspicious.',
  },
];

const PROVIDERS = ['All', 'Anthropic', 'OpenAI', 'Google', 'xAI', 'Meta', 'Mistral', 'DeepSeek', 'Moonshot', 'Alibaba', 'Cohere', 'Zhipu'];

// ─── Component ──────────────────────────────────────────────────────────────

export default function BenchmarksPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();

  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [sortKey, setSortKey] = useState('intelligence_index');
  const [sortDir, setSortDir] = useState('desc');
  const [providerFilter, setProviderFilter] = useState('All');

  const [selected, setSelected] = useState(new Set([
    'openai/gpt-5.1',
    'anthropic/claude-opus-4.7',
    'google/gemini-3-pro-preview',
    'x-ai/grok-4',
  ]));

  const [openRow, setOpenRow] = useState(null);
  const [isAdmin, setIsAdmin] = useState(false);

  // Load data
  useEffect(() => {
    api.listBenchmarks()
      .then(data => setRows(data))
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  // Am-I-admin probe (only when signed in)
  useEffect(() => {
    if (!user) return;
    let alive = true;
    api.isAdmin()
      .then(r => { if (alive) setIsAdmin(!!r.is_admin); })
      .catch(() => { if (alive) setIsAdmin(false); });
    return () => { alive = false; };
  }, [user]);

  // Derived: filtered + sorted rows
  const visible = useMemo(() => {
    let out = rows;
    if (providerFilter !== 'All') {
      out = out.filter(r => r.provider === providerFilter);
    }
    return [...out].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      if (typeof av === 'string') return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      return sortDir === 'asc' ? av - bv : bv - av;
    });
  }, [rows, sortKey, sortDir, providerFilter]);

  // Council composite: max score per suite across selected models
  const council = useMemo(() => {
    const selectedRows = rows.filter(r => selected.has(r.model_id));
    const composite = {};
    for (const s of SUITES) {
      const vals = selectedRows.map(r => r[s.key]).filter(v => v != null);
      composite[s.key] = vals.length ? Math.max(...vals) : null;
    }
    return { rows: selectedRows, composite };
  }, [rows, selected]);

  // Council vs each individual model: how many suites does the council beat?
  const councilWins = useMemo(() => {
    const out = [];
    for (const r of rows) {
      let wins = 0, total = 0;
      for (const s of SUITES) {
        if (r[s.key] != null && council.composite[s.key] != null) {
          total++;
          if (council.composite[s.key] > r[s.key]) wins++;
        }
      }
      out.push({ row: r, wins, total });
    }
    return out
      .filter(w => w.total >= 4 && !selected.has(w.row.model_id))
      .sort((a, b) => b.wins - a.wins)
      .slice(0, 3);
  }, [rows, council, selected]);

  const toggleSelect = (id) => {
    setSelected(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        if (next.size <= 2) return prev; // require at least 2
        next.delete(id);
      } else {
        if (next.size >= 7) return prev; // cap at 7
        next.add(id);
      }
      return next;
    });
  };

  const sortBy = (key) => {
    if (sortKey === key) setSortDir(d => d === 'asc' ? 'desc' : 'asc');
    else { setSortKey(key); setSortDir('desc'); }
  };

  return (
    <MarketingChrome theme="light">
      {/* ── Hero ── */}
      <section className="bm-hero">
        <div className="bm-wrap">
          <p className="bm-eyebrow">LIVE BENCHMARKS</p>
          <h1 className="bm-h1">
            AI model benchmarks.<br />
            <em>Plus the one number no one else publishes.</em>
          </h1>
          <p className="bm-lead">
            Intelligence Index, GPQA Diamond, MATH-500, LiveCodeBench, MMLU-Pro, AIME 2025 — refreshed as labs publish.
            Then build a council and see how its <strong>ceiling</strong> compares to the best individual model.
          </p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('query', 'benchmarks-hero')} data-testid="benchmarks-hero-run">
              {user ? 'Run your own benchmark →' : 'Run your own benchmark →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="#council-builder" data-testid="benchmarks-hero-builder-link">Try the council builder</a>
          </div>
        </div>
      </section>

      {/* ── Intro prose ── */}
      <section className="bm-section bm-intro">
        <div className="bm-wrap-narrow">
          <p className="bm-prose">
            Every major lab publishes a self-congratulatory benchmark chart the day they release a model.
            This page aggregates third-party-verified scores across the suites that actually matter in 2026 —
            and adds one thing no static benchmark page can: a live calculation of <em>what a council of these
            models could do together</em>. For most production decisions, the right move isn't picking the top
            of any one column. It's running 2-3 of these models in a council and letting the chairman synthesise.
          </p>
        </div>
      </section>

      {/* ── Council Composite Builder (the differentiator) ── */}
      <section className="bm-section bm-builder" id="council-builder">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">THE COUNCIL CEILING</p>
          <h2 className="bm-h2">Build a council. See its ceiling.</h2>
          <p className="bm-section-sub">
            Pick 2–7 models. We compute the maximum score per suite across the council —
            the strongest possible answer a synthesis chairman could weave from the responses.
            The gold line is your council. Greys are individuals.
          </p>

          <div className="bm-builder-grid reveal">
            {/* Left: model picker */}
            <div className="bm-picker">
              <div className="bm-picker-label">Council members <span>({selected.size})</span></div>
              <div className="bm-picker-list">
                {rows.map(r => (
                  <label key={r.model_id} className={`bm-picker-item ${selected.has(r.model_id) ? 'on' : ''}`}>
                    <input
                      data-testid="benchmarks-picker-checkbox"
                      type="checkbox"
                      checked={selected.has(r.model_id)}
                      onChange={() => toggleSelect(r.model_id)}
                    />
                    <span className="bm-picker-name">{r.display_name}</span>
                    <span className="bm-picker-prov">{r.provider}</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Right: composite chart */}
            <div className="bm-chart">
              <div className="bm-chart-legend">
                <span className="bm-legend-swatch bm-legend-council" /> Council ceiling
                <span className="bm-legend-swatch bm-legend-individual" /> Individual models
              </div>
              <CompositeChart suites={SUITES} councilRows={council.rows} composite={council.composite} />
              {councilWins.length > 0 && (
                <div className="bm-takeaway">
                  {councilWins.map((w, i) => (
                    <div key={w.row.model_id} className="bm-takeaway-line">
                      {i === 0 ? 'This council beats ' : 'It beats '}
                      <strong>{w.row.display_name}</strong> on{' '}
                      <strong>{w.wins}/{w.total}</strong> suites.
                    </div>
                  ))}
                </div>
              )}
              <p className="bm-builder-caveat">
                The ceiling is theoretical — actual council answers come from synthesis, not selection.{' '}
                <a
                  data-testid="benchmarks-builder-try-link"
                  href={user ? '/app/chat' : '/signup?ref=benchmarks-builder'}
                  onClick={(e) => { e.preventDefault(); goCta('query', 'benchmarks-builder'); }}
                >Try a real council query →</a>
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* ── Sortable table ── */}
      <section className="bm-section bm-table-section" id="table">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">FULL TABLE</p>
          <h2 className="bm-h2">Every model, every suite.</h2>

          <div className="bm-chips">
            {PROVIDERS.map(p => (
              <button
                key={p}
                data-testid="benchmarks-provider-chip"
                className={`bm-chip ${providerFilter === p ? 'on' : ''}`}
                onClick={() => setProviderFilter(p)}
              >{p}</button>
            ))}
          </div>

          {error && <div className="bm-error">Couldn't load benchmarks: {error}</div>}
          {loading ? (
            <div className="bm-loading">Loading…</div>
          ) : (
            <div className="bm-table-wrap">
              <table className="bm-table">
                <thead>
                  <tr>
                    <th onClick={() => sortBy('display_name')} data-testid="benchmarks-sort-model">Model</th>
                    {SUITES.map(s => (
                      <th
                        key={s.key}
                        data-testid="benchmarks-sort-suite"
                        onClick={() => sortBy(s.key)}
                        className={sortKey === s.key ? 'sorted' : ''}
                        title={s.tooltip}
                      >
                        {s.label}{sortKey === s.key ? (sortDir === 'desc' ? ' ↓' : ' ↑') : ''}
                      </th>
                    ))}
                    <th onClick={() => sortBy('context_window')} data-testid="benchmarks-sort-context">Context</th>
                    <th>$ in / out</th>
                    <th>Updated</th>
                    {isAdmin && <th></th>}
                  </tr>
                </thead>
                <tbody>
                  {visible.map(r => (
                    <tr
                      key={r.model_id}
                      data-testid="benchmarks-row"
                      className={`${selected.has(r.model_id) ? 'in-council' : ''}`}
                      onClick={() => setOpenRow(r)}
                    >
                      <td className="bm-cell-model">
                        <div className="bm-cell-name">{r.display_name}</div>
                        <div className="bm-cell-prov">{r.provider}</div>
                      </td>
                      {SUITES.map(s => (
                        <td key={s.key} className="bm-cell-score">
                          {r[s.key] != null ? r[s.key].toFixed(1) : '—'}
                        </td>
                      ))}
                      <td className="bm-cell-meta">{r.context_window ? `${Math.round(r.context_window / 1000)}k` : '—'}</td>
                      <td className="bm-cell-meta">
                        {r.input_cost_per_m_cents != null
                          ? `$${(r.input_cost_per_m_cents / 100).toFixed(2)} / $${(r.output_cost_per_m_cents / 100).toFixed(2)}`
                          : '—'}
                      </td>
                      <td className="bm-cell-meta">{new Date(r.last_updated).toLocaleDateString()}</td>
                      {isAdmin && (
                        <td className="bm-cell-admin">
                          <button
                            data-testid="benchmarks-admin-edit"
                            className="bm-admin-edit"
                            onClick={(e) => { e.stopPropagation(); setOpenRow({ ...r, _editing: true }); }}
                            title="Edit row"
                          >✎</button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      {/* ── Row drawer ── */}
      {openRow && (
        <RowDrawer
          row={openRow}
          isAdmin={isAdmin}
          onClose={() => setOpenRow(null)}
          onSaved={(updated) => {
            setRows(rs => rs.map(r => r.model_id === updated.model_id ? updated : r));
            setOpenRow(null);
          }}
        />
      )}

      {/* ── What each benchmark measures ── */}
      <section className="bm-section bm-explainers">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">WHAT EACH BENCHMARK MEASURES</p>
          <h2 className="bm-h2">Read the columns, not the marketing.</h2>
          <div className="bm-explainer-grid">
            {[
              { t: 'Intelligence Index', b: 'Composite score from Artificial Analysis combining reasoning, knowledge, and coding suites. The best single-number proxy for general capability.' },
              { t: 'GPQA Diamond', b: 'Graduate-level science Q&A. The "hard" subset experts get ~65%+ on. A clean reasoning signal.' },
              { t: 'MATH-500', b: 'Competition math. Tests step-by-step reasoning, not pattern matching.' },
              { t: 'LiveCodeBench', b: 'Competitive programming problems released AFTER each model\'s training cutoff. Resistant to contamination.' },
              { t: 'MMLU-Pro', b: 'Expert-domain reasoning across 14 disciplines. The harder successor to MMLU.' },
              { t: 'AIME 2025', b: 'American Invitational Math Exam 2025. Recent enough to be unseen by most training corpora.' },
            ].map(c => (
              <div className="bm-explainer reveal" key={c.t}>
                <div className="bm-explainer-title">{c.t}</div>
                <div className="bm-explainer-body">{c.b}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── How to read the numbers ── */}
      <section className="bm-section bm-howread">
        <div className="bm-wrap-narrow">
          <p className="bm-section-eyebrow">HOW TO READ THE NUMBERS</p>
          <h2 className="bm-h2">No model wins everything.</h2>
          <p className="bm-prose">
            A model that wins Intelligence Index but loses LiveCodeBench is great at reasoning narratives,
            weak at producing working code under time pressure. A model that wins MATH-500 but loses MMLU-Pro
            is strong at math-shape problems, weaker on cross-domain knowledge.
          </p>
          <blockquote className="bm-pull">
            A model dominating only one suite is suspicious. A model in the top quartile of three suites is real.
          </blockquote>
          <p className="bm-prose">
            Pick by the suite closest to your job — or convene a council and let the chairman synthesise. The
            council ceiling above is the upper bound on what that synthesis can achieve.
          </p>
        </div>
      </section>

      {/* ── FAQ ── */}
      <section className="bm-section bm-faq">
        <div className="bm-wrap-narrow">
          <p className="bm-section-eyebrow">FAQ</p>
          <h2 className="bm-h2">Frequently asked questions</h2>
          {FAQ.map(item => (
            <details key={item.q} className="bm-faq-item reveal">
              <summary data-testid="benchmarks-faq-item">{item.q}</summary>
              <p>{item.a}</p>
            </details>
          ))}
        </div>
      </section>

      {/* ── CTA Band ── */}
      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Stop reading benchmarks. Build a council.</h2>
          <p className="bm-cta-sub">Free to start. Pay as you go — $5 minimum top-up, credits never expire.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'benchmarks-band')} data-testid="benchmarks-band-cta">
              {user ? 'Open dashboard →' : 'Get API Key →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="/methodology" data-testid="benchmarks-band-methodology">Read the methodology</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

// ─── Composite chart (SVG, no libraries) ────────────────────────────────────

function CompositeChart({ suites, councilRows, composite }) {
  const w = 560, h = 280;
  const padX = 56, padY = 30;
  const innerW = w - padX * 2;
  const innerH = h - padY * 2;
  const stepX = suites.length > 1 ? innerW / (suites.length - 1) : innerW;
  const yFor = (v) => padY + innerH - (v / 100) * innerH;
  const xFor = (i) => padX + i * stepX;

  // Per-model polylines
  const modelLines = councilRows.map(r => {
    const pts = suites.map((s, i) => {
      const v = r[s.key];
      return v != null ? `${xFor(i)},${yFor(v)}` : null;
    });
    return { id: r.model_id, name: r.display_name, points: pts.filter(Boolean).join(' ') };
  });

  // Council ceiling polyline
  const councilPts = suites.map((s, i) => {
    const v = composite[s.key];
    return v != null ? `${xFor(i)},${yFor(v)}` : null;
  }).filter(Boolean).join(' ');

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="bm-chart-svg" aria-label="Council ceiling vs individual scores">
      {/* gridlines */}
      {[25, 50, 75, 100].map(g => (
        <g key={g}>
          <line x1={padX} x2={w - padX} y1={yFor(g)} y2={yFor(g)} className="bm-grid" />
          <text x={padX - 8} y={yFor(g) + 4} textAnchor="end" className="bm-grid-label">{g}</text>
        </g>
      ))}
      {/* x labels */}
      {suites.map((s, i) => (
        <text key={s.key} x={xFor(i)} y={h - 8} textAnchor="middle" className="bm-x-label">
          {s.label.replace(' ', ' ')}
        </text>
      ))}
      {/* individual lines */}
      {modelLines.map(m => (
        <polyline key={m.id} points={m.points} className="bm-line-individual" />
      ))}
      {/* council ceiling */}
      <polyline points={councilPts} className="bm-line-council" />
      {/* council dots */}
      {suites.map((s, i) => {
        const v = composite[s.key];
        if (v == null) return null;
        return <circle key={s.key} cx={xFor(i)} cy={yFor(v)} r="5" className="bm-dot-council" />;
      })}
    </svg>
  );
}

// ─── Row drawer (detail + admin edit) ───────────────────────────────────────

function RowDrawer({ row, isAdmin, onClose, onSaved }) {
  const [editing, setEditing] = useState(!!row._editing);
  const [form, setForm] = useState(() => ({ ...row }));
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState(null);

  const save = async () => {
    setSaving(true); setErr(null);
    try {
      const payload = {
        display_name: form.display_name,
        provider: form.provider,
        provider_logo_slug: form.provider_logo_slug,
        context_window: numOrNull(form.context_window),
        input_cost_per_m_cents: numOrNull(form.input_cost_per_m_cents),
        output_cost_per_m_cents: numOrNull(form.output_cost_per_m_cents),
        intelligence_index: numOrNull(form.intelligence_index),
        gpqa_diamond: numOrNull(form.gpqa_diamond),
        math_500: numOrNull(form.math_500),
        livecodebench: numOrNull(form.livecodebench),
        mmlu_pro: numOrNull(form.mmlu_pro),
        aime_2025: numOrNull(form.aime_2025),
        source_urls: form.source_urls || null,
        is_published: form.is_published !== false,
      };
      const updated = await api.updateBenchmark(row.model_id, payload);
      onSaved(updated);
    } catch (e) {
      setErr(e.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="bm-drawer-backdrop" onClick={onClose}>
      <aside className="bm-drawer" onClick={e => e.stopPropagation()}>
        <button className="bm-drawer-close" onClick={onClose} aria-label="Close" data-testid="benchmarks-drawer-close">×</button>
        <div className="bm-drawer-prov">{row.provider}</div>
        <h3 className="bm-drawer-name">{row.display_name}</h3>
        <div className="bm-drawer-id">{row.model_id}</div>

        {!editing ? (
          <>
            <div className="bm-drawer-grid">
              {SUITES.map(s => (
                <div key={s.key} className="bm-drawer-cell">
                  <div className="bm-drawer-label">{s.label}</div>
                  <div className="bm-drawer-val">{row[s.key] != null ? row[s.key].toFixed(1) : '—'}</div>
                  {row.source_urls?.[s.key] && (
                    <a className="bm-drawer-src" href={row.source_urls[s.key]} target="_blank" rel="noreferrer" data-testid="benchmarks-drawer-source">source ↗</a>
                  )}
                </div>
              ))}
            </div>
            <div className="bm-drawer-meta">
              <div><span>Context:</span> {row.context_window ? `${row.context_window.toLocaleString()} tokens` : '—'}</div>
              <div><span>Input cost:</span> {row.input_cost_per_m_cents != null ? `$${(row.input_cost_per_m_cents / 100).toFixed(2)} / M` : '—'}</div>
              <div><span>Output cost:</span> {row.output_cost_per_m_cents != null ? `$${(row.output_cost_per_m_cents / 100).toFixed(2)} / M` : '—'}</div>
              <div><span>Last updated:</span> {new Date(row.last_updated).toLocaleDateString()}</div>
            </div>
            {isAdmin && (
              <button className="mc-btn-primary" onClick={() => setEditing(true)} data-testid="benchmarks-drawer-edit">Edit row</button>
            )}
          </>
        ) : (
          <div className="bm-drawer-edit">
            {err && <div className="bm-error">{err}</div>}
            <Field label="Display name" value={form.display_name} onChange={v => setForm({ ...form, display_name: v })} />
            <Field label="Provider" value={form.provider} onChange={v => setForm({ ...form, provider: v })} />
            <Field label="Context window (tokens)" value={form.context_window} onChange={v => setForm({ ...form, context_window: v })} />
            <Field label="Input cost (¢/M)" value={form.input_cost_per_m_cents} onChange={v => setForm({ ...form, input_cost_per_m_cents: v })} />
            <Field label="Output cost (¢/M)" value={form.output_cost_per_m_cents} onChange={v => setForm({ ...form, output_cost_per_m_cents: v })} />
            {SUITES.map(s => (
              <Field key={s.key} label={s.label} value={form[s.key]} onChange={v => setForm({ ...form, [s.key]: v })} />
            ))}
            <div className="bm-drawer-actions">
              <button className="mc-btn-ghost" onClick={() => setEditing(false)} disabled={saving} data-testid="benchmarks-drawer-cancel">Cancel</button>
              <button className="mc-btn-primary" onClick={save} disabled={saving} data-testid="benchmarks-drawer-save">{saving ? 'Saving…' : 'Save'}</button>
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}

function Field({ label, value, onChange }) {
  return (
    <label className="bm-field">
      <span>{label}</span>
      <input value={value ?? ''} onChange={e => onChange(e.target.value)} data-testid="benchmarks-field-input" />
    </label>
  );
}

function numOrNull(v) {
  if (v === '' || v == null) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

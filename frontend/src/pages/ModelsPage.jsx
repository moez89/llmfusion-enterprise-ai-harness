import { useEffect, useMemo, useState } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import { api } from '../api';
import './BenchmarksPage.css';
import './ModelsPage.css';

const PRESETS = [
  {
    name: 'Reasoning Council',
    blurb: 'Deep, multi-step reasoning. Best for analysis, planning, and ambiguous decisions.',
    members: ['Claude Opus 4.7', 'GPT-5.1', 'Gemini 3 Pro', 'Grok 4'],
  },
  {
    name: 'Code Review',
    blurb: 'Catches bugs across paradigms. Suggests alternatives. Evaluates trade-offs.',
    members: ['Claude Sonnet 4.5', 'GPT-5.1', 'DeepSeek V4', 'Qwen 3.6 Plus'],
  },
  {
    name: 'Research',
    blurb: 'Maximum breadth for literature review, fact-checking, and comprehensive analysis.',
    members: ['Claude Opus 4.7', 'GPT-5.1', 'Gemini 3 Pro', 'Grok 4', 'DeepSeek V4'],
  },
  {
    name: 'Cost-Aware',
    blurb: 'Solid quality at minimal cost. Pair with the council ceiling for free quality lift.',
    members: ['Kimi K2.5', 'Qwen 3.6 Plus', 'DeepSeek V4', 'GLM 5.1'],
  },
];

export default function ModelsPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();
  const [rows, setRows] = useState([]);
  const [providerFilter, setProviderFilter] = useState('All');
  const [search, setSearch] = useState('');

  useEffect(() => {
    api.listBenchmarks().then(setRows).catch(() => setRows([]));
  }, []);

  const providers = useMemo(() => {
    const s = new Set(rows.map(r => r.provider));
    return ['All', ...[...s].sort()];
  }, [rows]);

  const visible = useMemo(() => {
    return rows.filter(r => {
      if (providerFilter !== 'All' && r.provider !== providerFilter) return false;
      if (search && !`${r.display_name} ${r.provider} ${r.model_id}`.toLowerCase().includes(search.toLowerCase())) return false;
      return true;
    });
  }, [rows, providerFilter, search]);

  return (
    <MarketingChrome theme="light">
      <section className="bm-hero md-hero">
        <div className="bm-wrap">
          <p className="bm-eyebrow">THE COUNCIL</p>
          <h1 className="bm-h1">Pick your council. <em>Up to 12 models + 1 chairman.</em></h1>
          <p className="bm-lead">
            Mix and match frontier and specialist models to build the right council for your use case.
            Drop-in compatible with the OpenAI SDK.
          </p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('assemble', 'models-hero')} data-testid="models-hero-cta">
              {user ? 'Build a council →' : 'Assemble your council →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="#catalog" data-testid="models-hero-catalog-link">See the catalog</a>
          </div>
        </div>
      </section>

      {/* Catalog */}
      <section className="bm-section md-catalog" id="catalog">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">FULL ROSTER</p>
          <h2 className="bm-h2">Frontier models, ready to deliberate.</h2>

          <div className="md-controls">
            <input
              data-testid="models-search"
              className="md-search"
              placeholder="Search models…"
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
            <div className="bm-chips">
              {providers.map(p => (
                <button
                  key={p}
                  data-testid="models-provider-chip"
                  className={`bm-chip ${providerFilter === p ? 'on' : ''}`}
                  onClick={() => setProviderFilter(p)}
                >{p}</button>
              ))}
            </div>
          </div>

          <div className="md-grid">
            {visible.map(r => (
              <div key={r.model_id} className="md-card reveal">
                <div className="md-card-prov">{r.provider}</div>
                <div className="md-card-name">{r.display_name}</div>
                <div className="md-card-id">{r.model_id}</div>
                <div className="md-card-meta">
                  <div>
                    <span>Context</span>
                    {r.context_window ? `${Math.round(r.context_window / 1000)}k` : '—'}
                  </div>
                  <div>
                    <span>Input</span>
                    {r.input_cost_per_m_cents != null ? `$${(r.input_cost_per_m_cents / 100).toFixed(2)}/M` : '—'}
                  </div>
                  <div>
                    <span>Intelligence</span>
                    {r.intelligence_index != null ? r.intelligence_index.toFixed(1) : '—'}
                  </div>
                  <div>
                    <span>Code</span>
                    {r.livecodebench != null ? r.livecodebench.toFixed(1) : '—'}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <p className="md-link">
            <a href="/benchmarks" data-testid="models-benchmarks-link">See the full benchmark scores →</a>
          </p>
        </div>
      </section>

      {/* Presets */}
      <section className="bm-section md-presets">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">PRE-BUILT COUNCILS</p>
          <h2 className="bm-h2">Don't build from scratch. Start from a preset.</h2>
          <div className="md-preset-grid">
            {PRESETS.map(p => (
              <div className="md-preset reveal" key={p.name}>
                <h3>{p.name}</h3>
                <p>{p.blurb}</p>
                <div className="md-preset-members">
                  {p.members.map(m => <span className="md-preset-chip" key={m}>{m}</span>)}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Pick who sits at the table.</h2>
          <p className="bm-cta-sub">Build a custom council in the dashboard. Save it. Reuse it.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'models-band')} data-testid="models-band-cta">{user ? 'Open dashboard →' : 'Get API Key →'}</button>
            <a className="mc-btn-ghost mc-btn-lg" href="/benchmarks" data-testid="models-band-benchmarks">Compare on benchmarks</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

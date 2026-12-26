import { useState } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';
import './ConfidencePage.css';

const DEMO_QUERIES = [
  {
    q: 'Is microservices always better than monolith at scale?',
    agreement: 50,
    models: [
      { name: 'Claude Opus 4.7', stance: 'It depends — modular monolith first; extract services on real coupling pain.', vote: 'caveat' },
      { name: 'GPT-5.1',         stance: 'Default to a modular monolith. Microservices only when an isolation problem is real.', vote: 'caveat' },
      { name: 'Gemini 3 Pro',    stance: 'Microservices pay off above 50 engineers; monoliths are faster below that.', vote: 'dissent' },
      { name: 'Grok 4',          stance: 'Monolith. The "microservice tax" is usually paid before the benefit lands.', vote: 'caveat' },
    ],
    synthesis: 'The council strongly favours starting with a modular monolith and extracting services only when a concrete isolation pain appears (deploy contention, language mismatch, distinct scaling profile). One dissent flags the org-size threshold (~50 engineers) — worth noting but not the deciding factor for most teams.',
  },
  {
    q: 'Should this contract include a liquidated damages clause?',
    agreement: 75,
    models: [
      { name: 'Claude Opus 4.7', stance: 'Yes if the loss from breach is hard to quantify after the fact; cap at reasonable estimate.', vote: 'support' },
      { name: 'GPT-5.1',         stance: 'Yes, but pair with mitigation obligations; otherwise it reads as a penalty.', vote: 'support' },
      { name: 'Gemini 3 Pro',    stance: 'Generally yes, with a sole-remedy clause to prevent double-recovery.', vote: 'support' },
      { name: 'Grok 4',          stance: 'Only if the damages are a genuine pre-estimate — otherwise unenforceable in most jurisdictions.', vote: 'dissent' },
    ],
    synthesis: 'Three members support including the clause, conditioned on a defensible pre-estimate of harm. One dissents on enforceability — that dissent is the operative caveat: get the number right or the clause does nothing. Recommended: include, document the basis, cap at a reasonable estimate, and pair with sole-remedy language.',
  },
  {
    q: 'What\'s the best database for a real-time analytics pipeline?',
    agreement: 25,
    models: [
      { name: 'Claude Opus 4.7', stance: 'ClickHouse — proven at scale with materialised views for low-latency reads.', vote: 'dissent' },
      { name: 'GPT-5.1',         stance: 'Apache Pinot if you need sub-second on streaming ingestion.', vote: 'dissent' },
      { name: 'Gemini 3 Pro',    stance: 'TimescaleDB if the data is time-series-shaped; Postgres ecosystem is a moat.', vote: 'dissent' },
      { name: 'Grok 4',          stance: 'DuckDB on Parquet if you can batch; ClickHouse if you can\'t.', vote: 'dissent' },
    ],
    synthesis: 'The council does not converge — every member proposes a different system optimised for a different shape of "real-time". The synthesis is a decision tree: streaming + sub-second user-facing → Pinot; analytical SQL at scale → ClickHouse; time-series-native + Postgres ecosystem → Timescale; batch tolerant → DuckDB on Parquet. The disagreement here is the answer: the right database depends on which of those four scenarios you\'re actually in.',
  },
];

export default function ConfidencePage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();
  const [active, setActive] = useState(0);
  const demo = DEMO_QUERIES[active];

  const badgeClass = demo.agreement >= 80 ? 'high' : demo.agreement >= 50 ? 'mid' : 'low';
  const badgeLabel = demo.agreement >= 80 ? 'High confidence' : demo.agreement >= 50 ? 'Mixed confidence' : 'Contested';

  return (
    <MarketingChrome theme="light">
      {/* Hero */}
      <section className="bm-hero cf-hero">
        <div className="bm-wrap">
          <p className="bm-eyebrow">CONFIDENCE &amp; TRANSPARENCY</p>
          <h1 className="bm-h1">The disagreement <em>is the signal.</em></h1>
          <p className="bm-lead">
            Every other AI gives you an answer. Counsel gives you an answer — and shows you where the models agreed,
            where they diverged, and why the synthesis chose what it chose.
          </p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('query', 'confidence-hero')} data-testid="confidence-hero-cta">
              {user ? 'Open the council →' : 'See it in your own queries →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="#demo" data-testid="confidence-hero-demo-link">Try the demo</a>
          </div>
        </div>
      </section>

      {/* Anatomy of a Council Response */}
      <section className="bm-section cf-anatomy">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">ANATOMY</p>
          <h2 className="bm-h2">What a council response looks like.</h2>
          <div className="cf-anatomy-card reveal">
            <div className="cf-anatomy-q">
              <div className="cf-anatomy-q-label">QUERY</div>
              <div className="cf-anatomy-q-text">Should we expand into Southeast Asian markets in Q3?</div>
            </div>
            <div className="cf-anatomy-synthesis">
              <div className="cf-anatomy-badges">
                <span className="cf-badge cf-badge-high">92% Council Agreement</span>
                <span className="cf-badge cf-badge-blue">4/4 Models Responded</span>
              </div>
              <p className="cf-anatomy-body">
                Three of four council members recommend delaying to Q4 — currency headwinds and a regulatory review
                window create avoidable execution risk. One member flagged a competitor-vacuum window closing in Q3
                that the synthesis incorporates as a caveat: if launch is the only path to defend share against a
                specific competitor, the Q3 risk is worth taking.
              </p>
              <details className="cf-trace">
                <summary data-testid="confidence-trace-toggle">Reasoning trace</summary>
                <div className="cf-trace-models">
                  {[
                    { name: 'Claude Opus 4.7', score: 92, view: 'Delay to Q4. The regulatory window closes Oct 14; launching into it is uncontrolled risk.', dissent: false },
                    { name: 'GPT-5.1',         score: 89, view: 'Delay. Currency exposure is unhedged and the Q3 banking holiday compresses go-live by 9 working days.', dissent: false },
                    { name: 'Gemini 3 Pro',    score: 88, view: 'Delay. Competitor-vacuum argument is weaker than it looks — share recovers in 2-3 quarters even if entry is later.', dissent: false },
                    { name: 'Grok 4',          score: 71, view: 'Launch Q3 if the competitor-vacuum window is the strategic priority. The regulatory risk is real but mitigable.', dissent: true },
                  ].map(m => (
                    <div key={m.name} className={`cf-trace-model ${m.dissent ? 'dissent' : ''}`}>
                      <div className="cf-trace-name">
                        {m.name}
                        {m.dissent && <span className="cf-trace-dissent">DISSENT</span>}
                      </div>
                      <div className="cf-trace-view">"{m.view}"</div>
                      <div className="cf-trace-score">Peer score: {m.score}</div>
                    </div>
                  ))}
                </div>
              </details>
              <div className="cf-anatomy-meta">
                <span>2026-06-03 14:22 UTC</span>
                <span>4 models · 3.4s total · chairman: Gemini 3 Pro</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Why disagreement matters */}
      <section className="bm-section cf-why">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">WHY DISAGREEMENT MATTERS</p>
          <h2 className="bm-h2">Agreement is confidence. Disagreement is a caveat worth naming.</h2>
          <div className="cf-scenarios">
            {[
              { c: 'high', label: '4/4 Agree',          body: 'High confidence. The synthesis is strong. Act on it.' },
              { c: 'mid',  label: '3/4 Agree, 1 Dissents', body: 'The dissent might contain the most important nuance. Read it.' },
              { c: 'low',  label: '2/2 Split',          body: 'This is a genuinely contested question. The synthesis names the trade-off. You decide.' },
            ].map(s => (
              <div key={s.label} className={`cf-scenario cf-scenario-${s.c} reveal`}>
                <div className="cf-scenario-label">{s.label}</div>
                <p className="cf-scenario-body">{s.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Interactive demo */}
      <section className="bm-section cf-demo" id="demo">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">TRY IT YOURSELF</p>
          <h2 className="bm-h2">Pick a question. See the council think.</h2>
          <div className="cf-demo-tabs">
            {DEMO_QUERIES.map((d, i) => (
              <button
                key={d.q}
                data-testid="confidence-demo-tab"
                className={`cf-demo-tab ${active === i ? 'on' : ''}`}
                onClick={() => setActive(i)}
              >{d.q}</button>
            ))}
          </div>
          <div className="cf-demo-output reveal">
            <div className="cf-anatomy-badges">
              <span className={`cf-badge cf-badge-${badgeClass}`}>{demo.agreement}% Council Agreement</span>
              <span className="cf-badge cf-badge-blue">{badgeLabel}</span>
            </div>
            <div className="cf-demo-models">
              {demo.models.map(m => (
                <div key={m.name} className={`cf-demo-model cf-vote-${m.vote}`}>
                  <div className="cf-demo-model-name">{m.name}</div>
                  <div className="cf-demo-model-stance">"{m.stance}"</div>
                </div>
              ))}
            </div>
            <div className="cf-demo-synthesis">
              <div className="cf-demo-synthesis-label">CHAIRMAN SYNTHESIS</div>
              <p>{demo.synthesis}</p>
            </div>
          </div>
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">See the reasoning behind every answer.</h2>
          <p className="bm-cta-sub">Counsel ships confidence scores and per-model attribution by default.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'confidence-band')} data-testid="confidence-band-cta">{user ? 'Open dashboard →' : 'Get API Key →'}</button>
            <a className="mc-btn-ghost mc-btn-lg" href="/methodology" data-testid="confidence-band-methodology">Read the methodology</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

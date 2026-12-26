import { useState } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';
import './VsSingleModelPage.css';

const EXAMPLES = [
  {
    q: 'Should we expand into Southeast Asian markets in Q3?',
    single: {
      model: 'GPT-5.1',
      a: 'Yes. Q3 has favourable currency dynamics in three of the major SEA markets, the regulatory environment is stable, and competitor entry is slowing. Recommend launching in Singapore first, then Vietnam.',
    },
    council: {
      agreement: 74,
      a: 'Three of four members recommend delaying to Q4. Currency exposure is unhedged through Q3 and a regulatory review window closes Oct 14. One member dissents on competitor-vacuum grounds — that risk window is real but recoverable within two quarters. Recommended: delay to Q4, hedge currency through Q1, monitor the competitor window monthly.',
      dissent: 'Gemini 3 Pro flagged competitor-vacuum closing in Q3 — the synthesis incorporates as a caveat, not a counter-recommendation.',
    },
  },
  {
    q: 'Is this contract clause enforceable?',
    single: {
      model: 'GPT-5.1',
      a: 'The clause is enforceable under standard contract law. The language is sufficiently specific and the consideration is adequate.',
    },
    council: {
      agreement: 50,
      a: 'The council splits 2/2 on enforceability. The clause is structurally enforceable but its operative numbers don\'t pass the "genuine pre-estimate of damages" test in two of the four named jurisdictions. Recommended: rewrite the damages calculation with documented basis, or accept that the clause may be void in those jurisdictions.',
      dissent: 'The split is the answer here: the synthesis names the trade-off rather than papering over it.',
    },
  },
  {
    q: 'What database should we use for real-time analytics?',
    single: {
      model: 'GPT-5.1',
      a: 'Use ClickHouse. It\'s the standard for high-throughput analytical queries.',
    },
    council: {
      agreement: 25,
      a: 'No convergence. Every member proposed a different database for a different shape of "real-time": Pinot for sub-second streaming, ClickHouse for analytical SQL at scale, Timescale for time-series-native + Postgres ecosystem, DuckDB for batch-tolerant analytics. The decision branches on which of those four scenarios you\'re actually in.',
      dissent: 'When models can\'t converge, the question is under-specified. The synthesis reflects that.',
    },
  },
];

export default function VsSingleModelPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();
  const [active, setActive] = useState(0);
  const ex = EXAMPLES[active];

  return (
    <MarketingChrome theme="light">
      {/* Split hero */}
      <section className="vsm-hero">
        <div className="vsm-hero-grid">
          <div className="vsm-hero-half vsm-hero-left">
            <div className="vsm-hero-half-inner">
              <h2 className="vsm-side-h">One model.</h2>
              <div className="vsm-dot-one">●</div>
              <p className="vsm-side-sub">One perspective. One set of biases. One chance to be wrong.</p>
            </div>
          </div>
          <div className="vsm-hero-divider" />
          <div className="vsm-hero-half vsm-hero-right">
            <div className="vsm-hero-half-inner">
              <h2 className="vsm-side-h">Many minds.</h2>
              <div className="vsm-dot-many">
                {[...Array(12)].map((_, i) => <span key={i} className="vsm-dot" style={{ '--i': i }} />)}
                <span className="vsm-dot-center" />
              </div>
              <p className="vsm-side-sub">Every perspective weighed. Disagreements surfaced. One considered answer.</p>
            </div>
          </div>
        </div>
        <div className="vsm-hero-cta">
          <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('query', 'vssingle-hero')} data-testid="vs-single-model-hero-cta">
            {user ? 'Try a council query →' : 'Give your AI a second opinion →'}
          </button>
        </div>
      </section>

      {/* Risk stats */}
      <section className="bm-section vsm-stats-section">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">THE RISK OF ONE</p>
          <h2 className="bm-h2">Every model is brilliant. Every model has blind spots.</h2>
          <div className="vsm-stats">
            {[
              { n: '4/10', l: 'queries where frontier models confidently diverge on factual questions' },
              { n: '0%',   l: 'of single-model APIs that flag their own uncertainty' },
              { n: '15–30%', l: 'average quality improvement from multi-model synthesis' },
            ].map(s => (
              <div className="vsm-stat reveal" key={s.n}>
                <div className="vsm-stat-n">{s.n}</div>
                <div className="vsm-stat-l">{s.l}</div>
              </div>
            ))}
          </div>
          <p className="vsm-stat-src">Sources: Artificial Analysis 2026 divergence study; LLM Consensus benchmark (n=100); MIT "Debating LLMs" (2024).</p>
        </div>
      </section>

      {/* Side-by-side demo */}
      <section className="bm-section vsm-demo-section">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">SEE THE DIFFERENCE</p>
          <h2 className="bm-h2">Same query. Two products. Different answers.</h2>
          <div className="vsm-tabs">
            {EXAMPLES.map((e, i) => (
              <button
                key={e.q}
                data-testid="vs-single-model-demo-tab"
                className={`vsm-tab ${active === i ? 'on' : ''}`}
                onClick={() => setActive(i)}
              >Q{i + 1}: {e.q}</button>
            ))}
          </div>
          <div className="vsm-panels">
            <div className="vsm-panel vsm-panel-single reveal">
              <div className="vsm-panel-label">SINGLE MODEL</div>
              <div className="vsm-panel-model">{ex.single.model}</div>
              <p className="vsm-panel-a">{ex.single.a}</p>
              <div className="vsm-panel-foot">No confidence signal. No caveats. No way to know if it's wrong.</div>
            </div>
            <div className="vsm-panel vsm-panel-council reveal">
              <div className="vsm-panel-label">COUNCIL</div>
              <div className="vsm-panel-badge">{ex.council.agreement}% Council Agreement</div>
              <p className="vsm-panel-a">{ex.council.a}</p>
              <div className="vsm-panel-foot vsm-panel-foot-dissent">{ex.council.dissent}</div>
            </div>
          </div>
        </div>
      </section>

      {/* Medical analogy */}
      <section className="bm-section vsm-medical">
        <div className="bm-wrap-narrow">
          <p className="bm-section-eyebrow">A SECOND OPINION</p>
          <blockquote className="bm-pull">
            If you had a medical question that could affect your life, would you trust a single doctor? Or would you want
            a panel of specialists debating the answer before giving you their consensus?
          </blockquote>
          <p className="bm-prose">
            We accept the value of a second opinion in every other consequential decision — medical, legal, financial,
            architectural. Why would AI be the exception? The cost of one more model is a few cents. The cost of one
            confidently wrong answer is much higher.
          </p>
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Your model is brilliant. It's also alone.</h2>
          <p className="bm-cta-sub">Convene a council in 60 seconds.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'vssingle-band')} data-testid="vs-single-model-band-cta">{user ? 'Open dashboard →' : 'Get API Key →'}</button>
            <a className="mc-btn-ghost mc-btn-lg" href="/confidence" data-testid="vs-single-model-band-confidence">See the confidence scores</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

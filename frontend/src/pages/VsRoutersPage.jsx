import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';
import './VsRoutersPage.css';

const ROWS = [
  ['Models per query',       '1 (best match)',                '3–12 (your choice)'],
  ['Output',                  'Single model response',         'Synthesised answer'],
  ['Confidence signal',       'None',                          'Agreement %, per-model attribution'],
  ['Reasoning trace',         'None',                          'Full peer review available'],
  ['Hallucination check',     'None',                          'Cross-model verification'],
  ['Best for',                'Cost optimisation',             'Decision quality'],
  ['Latency',                 '~30ms added',                   '~3–4s total'],
  ['Cost',                    'Lower per query',               'Higher per query, lower per mistake'],
  ['Cost of a wrong answer',  'N/A',                           'The question that justifies the product'],
];

export default function VsRoutersPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();

  return (
    <MarketingChrome theme="light">
      <section className="bm-hero">
        <div className="bm-wrap">
          <p className="bm-eyebrow">COUNSEL VS ROUTING</p>
          <h1 className="bm-h1">Routing picks one voice. <em>Counsel convenes the room.</em></h1>
          <p className="bm-lead">
            LLM routers optimise which model answers your question. Counsel makes all of them answer — then deliberates.
            Two products, two problems.
          </p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'vsrouters-hero')} data-testid="vs-routers-hero-cta">
              {user ? 'Open dashboard →' : 'Get API Key →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="#table" data-testid="vs-routers-hero-table-link">See the comparison</a>
          </div>
        </div>
      </section>

      {/* Two-panel comparison */}
      <section className="bm-section vr-twopanel-section">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">THE CORE DIFFERENCE</p>
          <h2 className="bm-h2">Same input. Fundamentally different intelligence.</h2>
          <div className="vr-twopanel">
            <div className="vr-panel vr-panel-router reveal">
              <div className="vr-panel-label">THE ROUTER</div>
              <div className="vr-flow">
                <div className="vr-node">User query</div>
                <div className="vr-arrow">↓</div>
                <div className="vr-node vr-node-dim">Classifier</div>
                <div className="vr-arrow">↓</div>
                <div className="vr-node vr-node-one">ONE model</div>
                <div className="vr-arrow">↓</div>
                <div className="vr-node vr-node-out">Single answer</div>
              </div>
              <p className="vr-panel-note">
                One classification decision. No second opinion. No confidence signal. If the router picks wrong,
                the answer is wrong and you have no way to tell.
              </p>
            </div>

            <div className="vr-panel vr-panel-council reveal">
              <div className="vr-panel-label">THE COUNCIL</div>
              <div className="vr-flow">
                <div className="vr-node">User query</div>
                <div className="vr-arrow">↓</div>
                <div className="vr-fanout">
                  <div className="vr-fan">GPT-5.1</div>
                  <div className="vr-fan">Claude</div>
                  <div className="vr-fan">Gemini</div>
                  <div className="vr-fan">Grok</div>
                </div>
                <div className="vr-arrow">↓</div>
                <div className="vr-node vr-node-dim">Anonymous peer review</div>
                <div className="vr-arrow">↓</div>
                <div className="vr-node vr-node-gold">Chairman synthesis</div>
                <div className="vr-arrow">↓</div>
                <div className="vr-node vr-node-out">Synthesised answer + confidence</div>
              </div>
              <p className="vr-panel-note">
                Every member answers. Each reviews the others anonymously. The chairman resolves conflicts and
                attaches a confidence score you can act on.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Comparison table */}
      <section className="bm-section vr-table-section" id="table">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">SIDE BY SIDE</p>
          <h2 className="bm-h2">Routers and councils solve different problems.</h2>
          <div className="vr-table-wrap reveal">
            <table className="vr-table">
              <thead>
                <tr>
                  <th></th>
                  <th>LLM Router</th>
                  <th className="vr-col-counsel">LLM Fusion</th>
                </tr>
              </thead>
              <tbody>
                {ROWS.map(([dim, r, c], i) => (
                  <tr key={dim} className={i === ROWS.length - 1 ? 'vr-emphasis' : ''}>
                    <td className="vr-dim">{dim}</td>
                    <td>{r}</td>
                    <td className="vr-col-counsel">{c}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* When each makes sense */}
      <section className="bm-section vr-when-section">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">HONEST POSITIONING</p>
          <h2 className="bm-h2">When each one is right.</h2>
          <div className="vr-when-grid">
            <div className="vr-when reveal">
              <h3>Use a router when…</h3>
              <ul>
                <li>Volume matters more than depth.</li>
                <li>Tokens are your primary cost concern.</li>
                <li>The task is well-defined and low-stakes.</li>
                <li>You're optimising a chat product where the bar is "good enough".</li>
              </ul>
            </div>
            <div className="vr-when vr-when-counsel reveal">
              <h3>Use Counsel when…</h3>
              <ul>
                <li>The answer shapes a decision.</li>
                <li>A hallucination would be costly.</li>
                <li>You need to know how confident the AI really is.</li>
                <li>You can defend "we asked 4 models" to a stakeholder reviewing the call.</li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Routing saves money. Counsel saves decisions.</h2>
          <p className="bm-cta-sub">Use both. Most teams do.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'vsrouters-band')} data-testid="vs-routers-band-cta">{user ? 'Open dashboard →' : 'Get API Key →'}</button>
            <a className="mc-btn-ghost mc-btn-lg" href="/benchmarks" data-testid="vs-routers-band-benchmarks">See the benchmarks</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';
import './UseCasesPage.css';

const VIGNETTES = [
  {
    eyebrow: 'LEGAL',
    title: 'Contract review where the fine print matters.',
    scenario: 'A SaaS company reviews a vendor agreement for liability exposure. A single model misses a force majeure clause buried in an addendum. The council catches it because three of four models flag the inconsistency against standard terms in the same industry.',
    output: {
      agreement: 78,
      key: 'GPT-5.1 flagged an unusual indemnification clause that other members classified as standard. The synthesis preserves the flag as a "review before signing" item.',
      takeaway: 'The 22% disagreement contained the most valuable insight.',
    },
  },
  {
    eyebrow: 'FINANCIAL',
    title: 'Investment analysis where nuance drives returns.',
    scenario: 'A research team analyses a mid-cap industrial for a long position. The single-model recommendation is buy. The council recommends buy on a 12-month horizon — with one dissent on inventory-build risk that the synthesis converts into an entry-price ceiling.',
    output: {
      agreement: 75,
      key: 'Three members support entry; Claude Opus 4.7 dissents on a working-capital trend that two of the others missed.',
      takeaway: 'Same direction. Different confidence. Materially different position sizing.',
    },
  },
  {
    eyebrow: 'MEDICAL',
    title: 'Patient-facing content where accuracy saves lives.',
    scenario: 'A health platform generates drug-interaction explainers. A single model produces clean prose but misses a contraindication for patients on a specific anticoagulant. The council catches it: two members independently flag the interaction; the chairman incorporates it as a prominent caveat at the top of the explainer.',
    output: {
      agreement: 88,
      key: 'High agreement on the body content; the dissent surfaces the specific contraindication the synthesis elevates to a top-of-page warning.',
      takeaway: 'Confidence without caveat is more dangerous than uncertainty. The council ships both.',
    },
  },
  {
    eyebrow: 'TECHNICAL',
    title: 'System design where the wrong choice compounds.',
    scenario: 'An engineering team evaluates microservices vs. modular monolith for a 30-person startup. The single-model recommendation is microservices. The council recommends a modular monolith with two named extraction triggers, citing the team-size threshold and deployment-coupling metrics.',
    output: {
      agreement: 75,
      key: 'Three members recommend modular monolith. One dissents on org-size grounds — that dissent becomes the trigger condition: extract services when headcount crosses ~50 or when deploy contention is measurable.',
      takeaway: 'The synthesis turns a binary recommendation into a decision rule.',
    },
  },
];

export default function UseCasesPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();

  return (
    <MarketingChrome theme="light">
      <section className="bm-hero uc-hero">
        <div className="bm-wrap">
          <p className="bm-eyebrow">USE CASES</p>
          <h1 className="bm-h1">For the questions where being wrong <em>costs more than asking twice.</em></h1>
          <p className="bm-lead">
            Legal analysis. Financial guidance. Medical information. Technical architecture. When the decision matters,
            counsel it.
          </p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'usecases-hero')} data-testid="use-cases-hero-cta">
              {user ? 'Open dashboard →' : 'Get API Key →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="#vignettes" data-testid="use-cases-hero-vignettes-link">See the use cases</a>
          </div>
        </div>
      </section>

      <div id="vignettes">
        {VIGNETTES.map((v, i) => (
          <section key={v.title} className={`bm-section uc-vignette ${i % 2 === 0 ? 'uc-bg-cream' : 'uc-bg-white'}`}>
            <div className="bm-wrap">
              <div className="uc-vignette-grid">
                <div className="uc-vignette-text reveal">
                  <p className="bm-section-eyebrow">{v.eyebrow}</p>
                  <h2 className="bm-h2">{v.title}</h2>
                  <p className="bm-prose">{v.scenario}</p>
                </div>
                <div className="uc-vignette-output reveal">
                  <div className="uc-output-card">
                    <div className="uc-output-badge">{v.output.agreement}% Council Agreement</div>
                    <div className="uc-output-key">
                      <div className="uc-output-key-label">KEY DIVERGENCE</div>
                      <p>{v.output.key}</p>
                    </div>
                    <div className="uc-output-takeaway">{v.output.takeaway}</div>
                  </div>
                </div>
              </div>
            </div>
          </section>
        ))}
      </div>

      {/* Decision framework */}
      <section className="bm-section uc-framework">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">WHEN TO USE COUNSEL</p>
          <h2 className="bm-h2">Three approaches. Three different jobs.</h2>
          <div className="uc-framework-grid">
            {[
              { t: 'Use a single model', b: 'For simple queries, chat, translation, summarisation. Fast and cheap. One perspective is enough.' },
              { t: 'Use a router',       b: 'For high-volume workloads where cost matters more than depth. Let a classifier pick the right model.' },
              { t: 'Use Counsel',        b: 'For decisions that compound. Where a hallucination would be costly. Where the disagreement between models is the signal you need.', counsel: true },
            ].map(c => (
              <div className={`uc-framework-card ${c.counsel ? 'on' : ''} reveal`} key={c.t}>
                <h3>{c.t}</h3>
                <p>{c.b}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Start with the decisions that matter most.</h2>
          <p className="bm-cta-sub">Free to start. Pay as you go — $5 minimum top-up, credits never expire.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'usecases-band')} data-testid="use-cases-band-cta">{user ? 'Open dashboard →' : 'Get API Key →'}</button>
            <a className="mc-btn-ghost mc-btn-lg" href="/methodology" data-testid="use-cases-band-methodology">Read the methodology</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';
import './MethodologyPage.css';

export default function MethodologyPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();

  return (
    <MarketingChrome theme="light">
      <section className="bm-hero mt-hero">
        <div className="bm-wrap-narrow">
          <p className="bm-eyebrow">TRUST &amp; METHODOLOGY</p>
          <h1 className="bm-h1">A council doesn't work because it's bigger. <em>It works because it's honest.</em></h1>
          <p className="bm-lead">
            The research, the mechanism, and the principles behind multi-model deliberation.
          </p>
        </div>
      </section>

      {/* Research */}
      <section className="bm-section mt-research">
        <div className="bm-wrap-narrow">
          <p className="bm-section-eyebrow">THE RESEARCH</p>
          <h2 className="bm-h2">Why multiple models outperform one.</h2>
          <p className="bm-prose">
            In statistical learning, ensembles consistently outperform individual models. The same principle applies to
            language models: aggregating diverse perspectives reduces the variance of any single predictor and surfaces
            blind spots that any one model would otherwise miss.
          </p>
          <p className="bm-prose">
            A 2024 study by MIT researchers (<em>Improving Factuality and Reasoning in Language Models through Multiagent
            Debate</em>) found that models produce more accurate results when they critique each other's responses across
            arithmetic, factuality, and reasoning benchmarks.
          </p>
          <p className="bm-prose">
            Independent testing across 100 expert-level questions in finance, law, medicine, and technology has shown
            multi-model synthesis matching or outperforming the best individual frontier model — without performance
            degradation on the questions where a single model was already correct.
          </p>
          <aside className="mt-callout reveal">
            This isn't a theory. It's a documented, replicated finding across multiple research groups.
            See <a href="/benchmarks">our live benchmark page</a> for the current frontier-model scores and how
            a council composite compares.
          </aside>
        </div>
      </section>

      {/* Mechanism */}
      <section className="bm-section mt-mechanism">
        <div className="bm-wrap-narrow">
          <p className="bm-section-eyebrow">THE MECHANISM</p>
          <h2 className="bm-h2">How anonymous peer review prevents groupthink.</h2>
          <ol className="mt-numbered">
            <li>
              <h3>Models respond independently.</h3>
              <p>
                No model sees the others' work during Stage 1. This prevents anchoring bias — the well-documented
                effect where the first answer in a sequence pulls subsequent answers toward it.
              </p>
            </li>
            <li>
              <h3>Reviews are anonymous.</h3>
              <p>
                During Stage 2, each model evaluates responses labelled A, B, C, D — without knowing which model
                produced which. This prevents reputation effects and removes any bias toward "what the famous model
                would say."
              </p>
            </li>
            <li>
              <h3>The chairman is designated, not dominant.</h3>
              <p>
                The synthesis model's job is integration, not opinion. It weighs the peer reviews, not its own
                preferences. The chairman is never also a council member — that separation is enforced in code.
              </p>
            </li>
          </ol>
          <blockquote className="bm-pull">
            The process is designed to make disagreement safe and convergence meaningful. The same design principles
            that make academic peer review robust apply here.
          </blockquote>
        </div>
      </section>

      {/* Karpathy origin */}
      <section className="bm-section mt-karpathy">
        <div className="bm-wrap-narrow">
          <p className="bm-section-eyebrow">ORIGIN</p>
          <h2 className="bm-h2">From a weekend project to a production platform.</h2>
          <p className="bm-prose">
            LLM Fusion was inspired by Andrej Karpathy's open-source LLM Council — a lightweight interface he built
            in a single weekend to query multiple models and have them review each other's work. The concept was simple:
            important questions deserve more than one opinion.
          </p>
          <p className="bm-prose">
            We took that idea and built the production infrastructure around it — streaming, caching, presets, confidence
            scoring, OpenAI-compatible auth, an MCP server, and an API that drops into any existing workflow.
          </p>
          <p className="mt-attribution">
            The original concept lives at <a href="https://github.com/karpathy/llm-council" target="_blank" rel="noreferrer">github.com/karpathy/llm-council</a>.<br />
            The production implementation lives at <a href="/">llmfusion.app</a>.
          </p>
        </div>
      </section>

      {/* Principles */}
      <section className="bm-section mt-principles">
        <div className="bm-wrap">
          <p className="bm-section-eyebrow">WHAT WE BELIEVE</p>
          <h2 className="bm-h2">Four principles.</h2>
          <div className="mt-principle-grid">
            {[
              { c: 'gold',   t: 'Deliberate, not fast.',     b: 'We choose calm precision over speed. The value is in the judgment.' },
              { c: 'orange', t: 'Plain and precise.',        b: 'Clarity beats cleverness. We use the simplest accurate word.' },
              { c: 'blue',   t: 'Honest about uncertainty.', b: 'Good counsel names its confidence and its caveats.' },
              { c: 'lime',   t: 'On your side.',             b: 'We exist to help someone decide — not to impress them.' },
            ].map(p => (
              <div className={`mt-principle mt-principle-${p.c} reveal`} key={p.t}>
                <h3>{p.t}</h3>
                <p>{p.b}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Build on a foundation of transparent reasoning.</h2>
          <p className="bm-cta-sub">Confidence scores, reasoning traces, and per-model attribution by default.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('apikey', 'methodology-band')} data-testid="methodology-band-cta">{user ? 'Open dashboard →' : 'Get API Key →'}</button>
            <a className="mc-btn-ghost mc-btn-lg" href="/benchmarks" data-testid="methodology-band-benchmarks">See the benchmarks</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

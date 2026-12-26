import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import './LandingPage.css';

const MODELS_COUNT_FALLBACK = '330+';

/* ─── SVG brand mark ─────────────────────────────────────────────────────── */
const DOT_COLORS = ['#d97757', '#6a9bcc', '#c0ff00'];
const RING_DOTS = Array.from({ length: 12 }, (_, i) => {
  const rad = (i * 30 * Math.PI) / 180;
  return { x: 200 + 130 * Math.sin(rad), y: 200 - 130 * Math.cos(rad), color: DOT_COLORS[i % 3] };
});

function BrandMark({ size = 48, animate = false }) {
  return (
    <svg viewBox="0 0 400 400" width={size} height={size} className={animate ? 'brand-mark-hero' : 'brand-mark'}>
      {RING_DOTS.map((d, i) => (
        <circle key={i} cx={d.x} cy={d.y} r="22" fill={d.color} opacity="0.92" />
      ))}
      <circle cx="200" cy="200" r="30" fill="#c9a227" />
    </svg>
  );
}

/* ─── Code panel tabs ────────────────────────────────────────────────────── */
const CODE_SAMPLES = {
  Python: `import requests

resp = requests.post(
  "https://api.llmfusion.app/api/v1/query",
  headers={"Authorization": "Bearer lc_YOUR_KEY"},
  json={"question": "What is the best sorting algorithm?", "council_id": "reasoning"}
)
print(resp.json()["stage3"]["content"])`,
  TypeScript: `const res = await fetch("https://api.llmfusion.app/api/v1/query", {
  method: "POST",
  headers: {
    "Authorization": "Bearer lc_YOUR_KEY",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ question: "What is the best sorting algorithm?", council_id: "reasoning" }),
});
const data = await res.json();
console.log(data.stage3.content);`,
  cURL: `curl -X POST https://api.llmfusion.app/api/v1/query \\
  -H "Authorization: Bearer lc_YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"question":"What is the best sorting algorithm?","council_id":"reasoning"}'`,
};

/* ─── Component ──────────────────────────────────────────────────────────── */
export default function LandingPage() {
  const navigate = useNavigate();
  const [codeTab, setCodeTab] = useState('Python');
  const [scrolled, setScrolled] = useState(false);
  const [email, setEmail] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);
  const [modelsCount, setModelsCount] = useState(MODELS_COUNT_FALLBACK);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll);
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    let cancelled = false;
    api.getModelsCount()
      .then(({ count }) => { if (!cancelled && count > 0) setModelsCount(String(count)); })
      .catch(() => { /* keep fallback */ });
    return () => { cancelled = true; };
  }, []);

  const goSignup = (e) => {
    e?.preventDefault();
    navigate('/signup');
  };

  return (
    <div className="lp">
      {/* ── Topbar ── */}
      <header className={`lp-topbar ${scrolled ? 'scrolled' : ''}`}>
        <div className="lp-topbar-inner">
          <a href="/" className="lp-logo-link" data-testid="landing-logo-home">
            <BrandMark size={32} />
            <span className="lp-logo-name">LLM Fusion</span>
          </a>
          <nav className="lp-topnav">
            <a href="#how-it-works" data-testid="landing-nav-how">How it works</a>
            <a href="/benchmarks" data-testid="landing-nav-benchmarks">Benchmarks</a>
            <a href="/models" data-testid="landing-nav-models">Models</a>
            <a href="/confidence" data-testid="landing-nav-confidence">Confidence</a>
            <a href="#pricing" data-testid="landing-nav-pricing">Pricing</a>
          </nav>
          <div className="lp-topbar-ctas">
            <button className="lp-btn-ghost" onClick={() => navigate('/login')} data-testid="landing-signin">Sign in</button>
            <button className="lp-btn-primary" onClick={goSignup} data-testid="landing-get-apikey">Get API Key</button>
          </div>
          <button data-testid="landing-menu-toggle"
            className="lp-menu-toggle"
            onClick={() => setMenuOpen(o => !o)}
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              {menuOpen ? (
                <><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></>
              ) : (
                <><line x1="3" y1="6" x2="21" y2="6" /><line x1="3" y1="12" x2="21" y2="12" /><line x1="3" y1="18" x2="21" y2="18" /></>
              )}
            </svg>
          </button>
        </div>
        {menuOpen && (
          <nav className="lp-mobile-menu">
            <a href="#how-it-works" onClick={() => setMenuOpen(false)} data-testid="landing-mobile-how">How it works</a>
            <a href="/benchmarks" onClick={() => setMenuOpen(false)} data-testid="landing-mobile-benchmarks">Benchmarks</a>
            <a href="/models" onClick={() => setMenuOpen(false)} data-testid="landing-mobile-models">Models</a>
            <a href="/confidence" onClick={() => setMenuOpen(false)} data-testid="landing-mobile-confidence">Confidence</a>
            <a href="/use-cases" onClick={() => setMenuOpen(false)} data-testid="landing-mobile-use-cases">Use cases</a>
            <a href="#pricing" onClick={() => setMenuOpen(false)} data-testid="landing-mobile-pricing">Pricing</a>
            <div className="lp-mobile-menu-actions">
              <button className="lp-btn-ghost" onClick={() => { setMenuOpen(false); navigate('/login'); }} data-testid="landing-mobile-signin">Sign in</button>
              <button className="lp-btn-primary" onClick={(e) => { setMenuOpen(false); goSignup(e); }} data-testid="landing-mobile-get-apikey">Get API Key</button>
            </div>
          </nav>
        )}
      </header>

      {/* ── Hero ── */}
      <section className="lp-hero">
        <div className="lp-hero-inner">
          <div className="lp-hero-text">
            <p className="lp-eyebrow">Multi-model AI deliberation</p>
            <h1 className="lp-h1">
              Multiple&nbsp;AI minds.<br />
              One&nbsp;synthesised answer.
            </h1>
            <p className="lp-hero-sub">
              LLM Fusion assembles a council of the world's best language models, has them deliberate anonymously, rank each other's responses, and hands the final synthesis to an impartial chairman.
            </p>
            <div className="lp-hero-actions">
              <button className="lp-btn-primary lp-btn-lg" onClick={goSignup} data-testid="landing-hero-start">Start for free</button>
              <button className="lp-btn-ghost lp-btn-lg" onClick={() => navigate('/login')} data-testid="landing-hero-signin">Sign in →</button>
            </div>
            <div className="lp-stats">
              <div className="lp-stat"><span className="lp-stat-n">{modelsCount}</span><span className="lp-stat-l">LLM Models</span></div>
              <div className="lp-stat-div" />
              <div className="lp-stat"><span className="lp-stat-n">3</span><span className="lp-stat-l">Stage Review</span></div>
              <div className="lp-stat-div" />
              <div className="lp-stat"><span className="lp-stat-n">$0</span><span className="lp-stat-l">to start</span></div>
              <div className="lp-stat-div" />
              <div className="lp-stat"><span className="lp-stat-n">∞</span><span className="lp-stat-l">Credits never expire</span></div>
            </div>
          </div>
          <div className="lp-hero-graphic">
            <BrandMark size={280} animate />
            <div className="lp-orbit lp-orbit-1" />
            <div className="lp-orbit lp-orbit-2" />
            <div className="lp-orbit lp-orbit-3" />
          </div>
        </div>
      </section>

      {/* ── How It Works ── */}
      <section className="lp-section lp-how" id="how-it-works">
        <div className="lp-section-inner">
          <p className="lp-section-eyebrow">The process</p>
          <h2 className="lp-h2">Three stages of deliberation</h2>
          <div className="lp-steps">
            {[
              { n: '01', title: 'Parallel responses', body: 'Every council member independently answers your question at the same time. No model sees another\'s answer yet.' },
              { n: '02', title: 'Anonymous peer review', body: 'Responses are labelled A, B, C… and each model evaluates and ranks all answers blind — eliminating favouritism.' },
              { n: '03', title: 'Chairman synthesis', body: 'An impartial chairman — not a council member — reads all responses and rankings, then writes the final definitive answer.' },
            ].map((s, i) => (
              <div className="lp-step" key={i}>
                <div className="lp-step-n">{s.n}</div>
                <h3 className="lp-step-title">{s.title}</h3>
                <p className="lp-step-body">{s.body}</p>
                {i < 2 && <div className="lp-step-arrow">→</div>}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── The Idea ── */}
      <section className="lp-section lp-idea">
        <div className="lp-section-inner lp-idea-grid">
          <div className="lp-idea-text">
            <p className="lp-section-eyebrow">The idea</p>
            <h2 className="lp-h2">Why one model isn't&nbsp;enough</h2>
            <ul className="lp-idea-bullets">
              <li><span className="lp-bullet-icon">◆</span> Each model has different training data, strengths, and blind spots. Combining them cancels out individual errors.</li>
              <li><span className="lp-bullet-icon">◆</span> Anonymous ranking prevents the sycophancy and position bias that plague single-model self-critique.</li>
              <li><span className="lp-bullet-icon">◆</span> The chairman receives the full deliberation context, producing answers that are better than any single participant.</li>
            </ul>
          </div>
          <div className="lp-idea-visual">
            <div className="lp-concept">
              <div className="lp-concept-row">
                {['GPT', 'Claude', 'Gemini', 'Grok', 'DeepSeek'].map(m => (
                  <div className="lp-model-chip" key={m}>{m}</div>
                ))}
              </div>
              <div className="lp-concept-arrow">↓ anonymous peer review ↓</div>
              <div className="lp-concept-chairman">Chairman synthesis</div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Models ── */}
      <section className="lp-section lp-models" id="models">
        <div className="lp-section-inner">
          <p className="lp-section-eyebrow">Council members</p>
          <h2 className="lp-h2">The world's best models, together</h2>
          <div className="lp-model-grid">
            {[
              { name: 'Anthropic', models: 'Claude Opus 4 · Claude Sonnet 4.5', color: '#d97757' },
              { name: 'OpenAI', models: 'GPT-5.1 · GPT-4o', color: '#6a9bcc' },
              { name: 'Google', models: 'Gemini 2.5 Pro · Gemini Flash', color: '#c9a227' },
              { name: 'xAI', models: 'Grok 4 · Grok 3', color: '#c0ff00' },
              { name: 'Mistral', models: 'Mistral Large · Codestral', color: '#b0aea5' },
              { name: 'DeepSeek', models: 'DeepSeek R1 · DeepSeek Coder', color: '#d97757' },
            ].map(p => (
              <div className="lp-provider-card" key={p.name} style={{ '--provider-color': p.color }}>
                <div className="lp-provider-dot" />
                <div className="lp-provider-name">{p.name}</div>
                <div className="lp-provider-models">{p.models}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── API ── */}
      <section className="lp-section lp-api" id="api">
        <div className="lp-section-inner">
          <div className="lp-api-grid">
            <div className="lp-api-text">
              <p className="lp-section-eyebrow lp-eyebrow-light">Developer API</p>
              <h2 className="lp-h2 lp-h2-light">Full API.<br />Multi-model intelligence.</h2>
              <p className="lp-api-sub">
                A comprehensive REST API and MCP server for programmatic access to the full 3-stage deliberation system. Query councils, manage conversations, track usage — and integrate with AI agents via MCP.
              </p>
              <button className="lp-btn-primary" onClick={goSignup} data-testid="landing-api-get-key">Get your API key →</button>
              <a href="/developers" className="lp-api-docs-link" style={{display:'inline-block',marginLeft:16,color:'#fff',textDecoration:'underline',opacity:0.9}} data-testid="landing-api-docs-link">View full API docs →</a>
            </div>
            <div className="lp-code-panel">
              <div className="lp-code-tabs">
                {Object.keys(CODE_SAMPLES).map(t => (
                  <button key={t} className={`lp-code-tab ${codeTab === t ? 'active' : ''}`} onClick={() => setCodeTab(t)} data-testid="landing-code-tab">{t}</button>
                ))}
              </div>
              <pre className="lp-code-block"><code>{CODE_SAMPLES[codeTab]}</code></pre>
            </div>
          </div>
        </div>
      </section>

      {/* ── Pricing ── */}
      <section className="lp-section lp-pricing" id="pricing">
        <div className="lp-section-inner">
          <p className="lp-section-eyebrow">Pricing</p>
          <h2 className="lp-h2">One price. No tiers. No expiry.</h2>
          <div className="lp-plan-single-wrap">
            <div className="lp-plan lp-plan-single">
              <div className="lp-plan-name">Pay-as-you-go</div>
              <div className="lp-plan-price"><span className="lp-plan-price-n">$1</span><span className="lp-plan-price-per">= 100 credits</span></div>
              <p className="lp-plan-tagline">Pay only for what you use — the same rate for everyone.</p>
              <ul className="lp-plan-features">
                <li>No subscription, no monthly fees</li>
                <li>$5 minimum top-up — packs of $5, $20, $50, $100 or any custom amount</li>
                <li>Credits never expire — no monthly reset, no lock-in</li>
                <li>Full access to every council</li>
              </ul>
              <button className="lp-plan-btn lp-plan-btn-featured" onClick={goSignup} data-testid="landing-pricing-start">Get started free</button>
            </div>
          </div>
          <p className="lp-pricing-note">Pay only for what you use. Credits never expire — no subscription, ever.</p>
        </div>
      </section>

      {/* ── CTA Band ── */}
      <section className="lp-cta-band">
        <div className="lp-section-inner lp-cta-inner">
          <h2 className="lp-cta-title">Ready to consult the council?</h2>
          <form className="lp-cta-form" onSubmit={goSignup}>
            <input
              data-testid="landing-cta-email"
              type="email"
              placeholder="your@email.com"
              className="lp-cta-input"
              value={email}
              onChange={e => setEmail(e.target.value)}
            />
            <button type="submit" className="lp-btn-primary lp-btn-lg" data-testid="landing-cta-submit">Get started free →</button>
          </form>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="lp-footer">
        <div className="lp-section-inner lp-footer-inner">
          <div className="lp-footer-brand">
            <BrandMark size={28} />
            <span className="lp-footer-name">LLM Fusion</span>
            <p className="lp-footer-tagline">Multi-model AI deliberation</p>
          </div>
          <div className="lp-footer-links">
            <div className="lp-footer-col">
              <div className="lp-footer-col-title">Product</div>
              <a href="#how-it-works" data-testid="landing-footer-how">How it works</a>
              <a href="/benchmarks" data-testid="landing-footer-benchmarks">Benchmarks</a>
              <a href="/models" data-testid="landing-footer-models">Models</a>
              <a href="/confidence" data-testid="landing-footer-confidence">Confidence</a>
              <a href="#pricing" data-testid="landing-footer-pricing">Pricing</a>
              <a href="/faq" data-testid="landing-footer-faq">FAQ</a>
            </div>
            <div className="lp-footer-col">
              <div className="lp-footer-col-title">Compare</div>
              <a href="/vs-routers" data-testid="landing-footer-vs-routers">vs. LLM Routers</a>
              <a href="/vs-single-model" data-testid="landing-footer-vs-single-model">vs. Single-Model AI</a>
              <a href="/use-cases" data-testid="landing-footer-use-cases">Use cases</a>
              <a href="/methodology" data-testid="landing-footer-methodology">Methodology</a>
            </div>
            <div className="lp-footer-col">
              <div className="lp-footer-col-title">Account</div>
              <a href="/signup" data-testid="landing-footer-signup">Sign up</a>
              <a href="/login" data-testid="landing-footer-login">Sign in</a>
              <a href="/app/billing" data-testid="landing-footer-billing">Billing</a>
              <a href="/app/settings" data-testid="landing-footer-settings">Settings</a>
            </div>
            <div className="lp-footer-col">
              <div className="lp-footer-col-title">Company</div>
              <a href="mailto:hello@llmfusion.app" data-testid="landing-footer-contact">Contact</a>
              <a href="/privacy" data-testid="landing-footer-privacy">Privacy</a>
              <a href="/terms" data-testid="landing-footer-terms">Terms</a>
            </div>
          </div>
        </div>
        <div className="lp-footer-bottom">
          <div className="lp-section-inner">
            <span>© 2026 LLM Fusion. All rights reserved.</span>
            <span>llmfusion.app</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

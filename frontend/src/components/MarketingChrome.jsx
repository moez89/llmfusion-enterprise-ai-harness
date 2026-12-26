import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './MarketingChrome.css';

const DOT_COLORS = ['#d97757', '#6a9bcc', '#c0ff00'];
const RING_DOTS = Array.from({ length: 12 }, (_, i) => {
  const rad = (i * 30 * Math.PI) / 180;
  return { x: 200 + 130 * Math.sin(rad), y: 200 - 130 * Math.cos(rad), color: DOT_COLORS[i % 3] };
});

export function BrandMark({ size = 48, animate = false }) {
  return (
    <svg viewBox="0 0 400 400" width={size} height={size} className={animate ? 'mc-mark-hero' : 'mc-mark'}>
      {RING_DOTS.map((d, i) => (
        <circle key={i} cx={d.x} cy={d.y} r="22" fill={d.color} opacity="0.92" />
      ))}
      <circle cx="200" cy="200" r="30" fill="#c9a227" />
    </svg>
  );
}

const NAV = [
  { href: '/#how-it-works', label: 'How it works' },
  { href: '/benchmarks', label: 'Benchmarks' },
  { href: '/models', label: 'Models' },
  { href: '/confidence', label: 'Confidence' },
  { href: '/use-cases', label: 'Use cases' },
  { href: '/methodology', label: 'Methodology' },
  { href: '/developers', label: 'Developers' },
  { href: '/faq', label: 'FAQ' },
];

/**
 * Topbar + Footer used by every marketing page. `theme="dark"` is for pages
 * with saffron heroes; `theme="light"` is for cream/white heroes. The topbar
 * always transitions to a cream surface after the user scrolls past the hero.
 */
export default function MarketingChrome({ theme = 'dark', children }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const goCta = useCta();
  const [scrolled, setScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    window.addEventListener('scroll', onScroll);
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const goPrimary = (e) => { e?.preventDefault(); goCta('apikey', 'chrome-topbar'); };
  const primaryLabel = user ? 'Open dashboard' : 'Get API Key';

  return (
    <div className={`mc mc-theme-${theme}`}>
      <header className={`mc-topbar ${scrolled ? 'scrolled' : ''}`}>
        <div className="mc-topbar-inner">
          <a href="/" className="mc-logo-link" data-testid="marketing-logo-home">
            <BrandMark size={32} />
            <span className="mc-logo-name">LLM Fusion</span>
          </a>
          <nav className="mc-topnav">
            {NAV.map(n => <a href={n.href} key={n.href} data-testid="marketing-topnav-link">{n.label}</a>)}
          </nav>
          <div className="mc-topbar-ctas">
            {!user && <button className="mc-btn-ghost" onClick={() => navigate('/login')} data-testid="marketing-signin">Sign in</button>}
            <button className="mc-btn-primary" onClick={goPrimary} data-testid="marketing-cta-primary">{primaryLabel}</button>
          </div>
          <button data-testid="marketing-menu-toggle"
            className="mc-menu-toggle"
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
          <nav className="mc-mobile-menu">
            {NAV.map(n => (
              <a href={n.href} key={n.href} onClick={() => setMenuOpen(false)} data-testid="marketing-mobile-nav-link">{n.label}</a>
            ))}
            <div className="mc-mobile-menu-actions">
              {!user && <button className="mc-btn-ghost" onClick={() => { setMenuOpen(false); navigate('/login'); }} data-testid="marketing-mobile-signin">Sign in</button>}
              <button className="mc-btn-primary" onClick={(e) => { setMenuOpen(false); goPrimary(e); }} data-testid="marketing-mobile-cta-primary">{primaryLabel}</button>
            </div>
          </nav>
        )}
      </header>

      <main className="mc-main">{children}</main>

      <footer className="mc-footer">
        <div className="mc-footer-inner">
          <div className="mc-footer-brand">
            <BrandMark size={28} />
            <span className="mc-footer-name">LLM Fusion</span>
            <p className="mc-footer-tagline">Many minds. One considered answer.</p>
          </div>
          <div className="mc-footer-links">
            <div className="mc-footer-col">
              <div className="mc-footer-col-title">Product</div>
              <a href="/#how-it-works" data-testid="marketing-footer-how">How it works</a>
              <a href="/benchmarks" data-testid="marketing-footer-benchmarks">Benchmarks</a>
              <a href="/models" data-testid="marketing-footer-models">Models</a>
              <a href="/confidence" data-testid="marketing-footer-confidence">Confidence</a>
              <a href="/faq" data-testid="marketing-footer-faq">FAQ</a>
            </div>
            <div className="mc-footer-col">
              <div className="mc-footer-col-title">Compare</div>
              <a href="/vs-routers" data-testid="marketing-footer-vs-routers">vs. LLM Routers</a>
              <a href="/vs-single-model" data-testid="marketing-footer-vs-single-model">vs. Single-Model AI</a>
              <a href="/use-cases" data-testid="marketing-footer-use-cases">Use cases</a>
              <a href="/methodology" data-testid="marketing-footer-methodology">Methodology</a>
            </div>
            <div className="mc-footer-col">
              <div className="mc-footer-col-title">Developers</div>
              <a href="/developers" data-testid="marketing-footer-developers">API Reference</a>
              <a href="/developers#mcp" data-testid="marketing-footer-mcp">MCP Integration</a>
              <a href="/app/settings" data-testid="marketing-footer-api-keys">API Keys</a>
            </div>
            <div className="mc-footer-col">
              <div className="mc-footer-col-title">Account</div>
              <a href="/signup" data-testid="marketing-footer-signup">Sign up</a>
              <a href="/login" data-testid="marketing-footer-login">Sign in</a>
              <a href="/app/billing" data-testid="marketing-footer-billing">Billing</a>
              <a href="/app/settings" data-testid="marketing-footer-settings">Settings</a>
            </div>
          </div>
        </div>
        <div className="mc-footer-bottom">
          <span>© 2026 LLM Fusion. All rights reserved.</span>
          <span>llmfusion.app</span>
        </div>
      </footer>
    </div>
  );
}

import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import { useAuth } from '../contexts/AuthContext';
import { useCta } from '../lib/useCta';
import './BenchmarksPage.css';
import './FaqPage.css';

// Keep in sync with frontend/scripts/page-meta/faq.mjs (prerendered copy).
const FAQ = [
  {
    q: 'What is a credit?',
    a: 'One credit equals one cent ($0.01) of usage at our pay-as-you-go rate — $1 buys 100 credits. Credits are the single currency for everything on LLM Fusion: council queries, code reviews, and API calls.',
  },
  {
    q: 'How is a query priced?',
    a: 'Each council query deducts credits based on the models your council actually used and the tokens they consumed. Bigger councils and longer answers cost more; you can inspect every deduction on the Billing page.',
  },
  {
    q: 'Do credits expire?',
    a: 'Never. Credits stay in your account until you use them — no monthly reset, no expiry date, no lock-in. Pay once, use them whenever you like.',
  },
  {
    q: 'Are credits refundable?',
    a: 'No. Credits are non-refundable and have no cash value, because we incur model-provider costs the moment your council runs. Since credits never expire, anything unused simply stays in your account. See the Terms of Service §13 for the formal policy.',
  },
  {
    q: 'How does pricing work?',
    a: 'Pure pay-as-you-go — no subscriptions, no monthly fees. You prepay credits at $1 = 100 credits and spend them as you query. The minimum top-up is $5, with packs of $5, $20, $50 and $100 (or any custom amount of $5 or more). Everyone pays the same rate.',
  },
  {
    q: 'Do new accounts get free credits?',
    a: 'Yes — every new account starts with 500 free credits to try the product, no card required. Referral rewards add another 500 credits each.',
  },
  {
    q: 'What happens when I run out of credits?',
    a: 'Queries pause until you top up. Buy a credit pack (from $5) at any time and you can continue immediately — credits are available the moment your payment clears.',
  },
  {
    q: 'Is there a subscription to cancel?',
    a: 'No. There is no subscription and no monthly fee, so there is nothing to cancel. Your credits are yours and never expire — you can stop using the service any time and pick back up later with the balance you have.',
  },
];

export default function FaqPage() {
  const { user } = useAuth();
  const goCta = useCta();
  useScrollReveal();

  return (
    <MarketingChrome theme="light">
      <section className="bm-hero faq-hero">
        <div className="bm-wrap-narrow">
          <p className="bm-eyebrow">FAQ</p>
          <h1 className="bm-h1">Credits, pricing &amp; billing — <em>answered plainly.</em></h1>
          <p className="bm-lead">
            One currency, no expiry, no surprises. $1 = 100 credits, and credits never expire.
          </p>
        </div>
      </section>

      <section className="bm-section bm-faq">
        <div className="bm-wrap-narrow">
          {FAQ.map(item => (
            <details key={item.q} className="bm-faq-item reveal">
              <summary data-testid="faq-item">{item.q}</summary>
              <p>{item.a}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="bm-cta-band">
        <div className="bm-wrap">
          <h2 className="bm-cta-h2">Start with 500 free credits.</h2>
          <p className="bm-cta-sub">No card required. Credits never expire.</p>
          <div className="bm-cta-row">
            <button className="mc-btn-primary mc-btn-lg" onClick={() => goCta('billing', 'faq-band')} data-testid="faq-band-cta">
              {user ? 'Open billing →' : 'Get started free →'}
            </button>
            <a className="mc-btn-ghost mc-btn-lg" href="/pricing.html" data-testid="faq-band-pricing">See pricing</a>
          </div>
        </div>
      </section>
    </MarketingChrome>
  );
}

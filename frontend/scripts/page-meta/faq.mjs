import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/faq';
const title = 'FAQ — Credits, Pricing & Billing | LLM Fusion';
const description = 'How LLM Fusion credits work: pure pay-as-you-go, $1 = 100 credits, $5 minimum top-up. No subscriptions, no monthly fees, and credits never expire. Non-refundable, no contracts.';
const ogTitle = 'Credits that never expire.';

// Keep in sync with frontend/src/pages/FaqPage.jsx (React copy).
const FAQ = [
  { q: 'What is a credit?', a: 'One credit equals one cent ($0.01) of usage at our pay-as-you-go rate — $1 buys 100 credits. Credits are the single currency for everything on LLM Fusion: council queries, code reviews, and API calls.' },
  { q: 'How is a query priced?', a: 'Each council query deducts credits based on the models your council actually used and the tokens they consumed. Bigger councils and longer answers cost more; you can inspect every deduction on the Billing page.' },
  { q: 'Do credits expire?', a: 'Never. Credits stay in your account until you use them — no monthly reset, no expiry date, no lock-in. Pay once, use them whenever you like.' },
  { q: 'Are credits refundable?', a: 'No. Credits are non-refundable and have no cash value, because we incur model-provider costs the moment your council runs. Since credits never expire, anything unused simply stays in your account. See the Terms of Service §13 for the formal policy.' },
  { q: 'How does pricing work?', a: 'Pure pay-as-you-go — no subscriptions, no monthly fees. You prepay credits at $1 = 100 credits and spend them as you query. The minimum top-up is $5, with packs of $5, $20, $50 and $100 (or any custom amount of $5 or more). Everyone pays the same rate.' },
  { q: 'Do new accounts get free credits?', a: 'Yes — every new account starts with 500 free credits to try the product, no card required. Referral rewards add another 500 credits each.' },
  { q: 'What happens when I run out of credits?', a: 'Queries pause until you top up. Buy a credit pack (from $5) at any time and you can continue immediately — credits are available the moment your payment clears.' },
  { q: 'Is there a subscription to cancel?', a: 'No. There is no subscription and no monthly fee, so there is nothing to cancel. Your credits are yours and never expire — you can stop using the service any time and pick back up later with the balance you have.' },
];

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('FAQ')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">FAQ</p>
  <h1>Credits, pricing &amp; billing — answered plainly.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">One currency, no expiry, no surprises. $1 = 100 credits, and credits never expire.</p>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  <h2>Pricing at a glance</h2>
  <ul>
    <li><strong>Pay-as-you-go</strong> — no subscription, no monthly fee. $1 = 100 credits, same rate for everyone.</li>
    <li><strong>$5 minimum top-up</strong> — packs of $5, $20, $50 and $100, or any custom amount of $5 or more.</li>
    <li><strong>Credits never expire</strong> — no monthly reset, no lock-in. Pay only for what you use.</li>
  </ul>
  <p>New accounts start with 500 free credits. Credits are non-refundable — see the <a href="/terms">Terms of Service</a>.</p>

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('FAQ', SITE_URL, path),
  faqJsonLd(FAQ),
];
export default meta;

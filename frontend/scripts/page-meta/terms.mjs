import { esc, breadcrumbJsonLd, webPageJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/terms';
const title = 'Terms of Service — LLM Fusion';
const description = 'LLM Fusion Terms of Service. Covers account registration, license grant, acceptable use, AI output disclaimers, EU AI Act compliance, pay-as-you-go fees and credits, IP rights, liability limitations, and dispute resolution. Governed by Dubai, UAE law. Effective July 8, 2026.';
const ogTitle = 'Terms of Service — LLM Fusion';

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('Terms of Service')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">LEGAL DOCUMENT</p>
  <h1>Terms of Service</h1>
  <p style="font-size:16px;color:#3a3a37;margin:0 0 8px;"><strong>Effective Date:</strong> July 8, 2026 &nbsp;|&nbsp; <strong>Version:</strong> 1.2</p>
  <p style="font-size:16px;color:#3a3a37;margin:0 0 24px;"><strong>Governing Law:</strong> Dubai, UAE</p>

  <blockquote>This Terms of Service Agreement is a legally binding contract between you and INS Sales and Solutions FZE LLC. Please read it carefully before using any part of the Service.</blockquote>

  <h2>1. Agreement to Terms</h2>
  <p>By creating an account or using the Services, you agree to be bound by these Terms. If acting on behalf of an entity, you represent that you have the authority to bind that entity.</p>

  <h2>2. Definitions</h2>
  <p>Key terms: API, Chairman, Council, Council Methodology, Credits ($0.01 each), Model Provider, Output, Plan, Prompt, Services, User Content.</p>

  <h2>3. Eligibility and Accounts</h2>
  <p>Must be 18+ years old. One account per entity. API keys use the lc_ prefix and must be kept confidential.</p>

  <h2>4. License Grant</h2>
  <p>Limited, non-exclusive, non-transferable license to use the Services. May not build competitive products or reverse-engineer.</p>

  <h2>5–6. Acceptable Use and Prohibited Conduct</h2>
  <p>Lawful purposes only. Prohibited: free-tier abuse, scraping, prompt injection attacks, unauthorized resale, sanctions violations.</p>

  <h2>7. AI Services and Limitations</h2>
  <p>Outputs are probabilistic — no guarantee of accuracy. Not professional advice. Not for high-risk applications (medical, legal, financial, critical infrastructure).</p>

  <h2>8. EU AI Act Compliance</h2>
  <p>Services use general-purpose AI models. Not certified for high-risk AI systems under Annex III. Users responsible for their own compliance assessments.</p>

  <h2>9. API Access and Rate Limits</h2>
  <p>Subject to service-wide rate limits and fair use policy. 99.5% monthly uptime target for all accounts.</p>

  <h2>10. Intellectual Property</h2>
  <p>Company retains all IP in the Services and Council Methodology. You own your Outputs, subject to compliance with Terms.</p>

  <h2>11. User Content</h2>
  <p>You retain ownership. Limited license granted to Company for service delivery and anonymized improvements.</p>

  <h2>12. Fees and Billing</h2>
  <p>Pure pay-as-you-go — no subscriptions, no monthly fees. $1 = 100 credits, $5 minimum top-up, same rate for everyone. Processed by Stripe.</p>

  <h2>13. Refunds and Credits</h2>
  <p>Credits are non-refundable, non-transferable, and never expire — no monthly reset, no lock-in. Your balance stays in your account until you use it.</p>

  <h2>14–16. Free Tier, Third Parties, Confidentiality</h2>
  <p>500 free welcome credits. Services use third-party Model Providers and OpenRouter. Mutual confidentiality obligations.</p>

  <h2>17–18. Warranties and Liability</h2>
  <p>Services provided "as is." Aggregate liability capped at fees paid in the prior 3 months or $100, whichever is greater.</p>

  <h2>19–20. Indemnification and Termination</h2>
  <p>Users indemnify the Company. Either party may terminate. Credits forfeited only on termination for breach.</p>

  <h2>21–23. Governing Law and Disputes</h2>
  <p>Governed by UAE and Dubai law. Mandatory arbitration via DIAC. Class action and jury trial waivers.</p>

  <h2>24–26. Modifications, General, Contact</h2>
  <p>30-day notice for material changes. Contact: chief@llmfusion.app, INS Sales and Solutions FZE LLC, Al Nahda 2, Dubai, UAE.</p>

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Terms of Service', SITE_URL, path),
];
export default meta;

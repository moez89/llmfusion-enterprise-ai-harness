import { esc, breadcrumbJsonLd, webPageJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/privacy';
const title = 'Privacy Policy — LLM Fusion';
const description = 'LLM Fusion Privacy Policy. Covers data collection, prompt handling, cookies, GDPR, CCPA/CPRA, UAE PDPL, and PIPEDA compliance. Prompts retained 30 days by default. We do not sell your personal data. Effective July 8, 2026.';
const ogTitle = 'Privacy Policy — LLM Fusion';

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('Privacy Policy')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">LEGAL DOCUMENT</p>
  <h1>Privacy Policy</h1>
  <p style="font-size:16px;color:#3a3a37;margin:0 0 8px;"><strong>Effective Date:</strong> July 8, 2026 &nbsp;|&nbsp; <strong>Version:</strong> 1.1</p>
  <p style="font-size:16px;color:#3a3a37;margin:0 0 24px;"><strong>Frameworks:</strong> GDPR, CCPA/CPRA, UAE PDPL, PIPEDA</p>

  <blockquote>LLM Fusion is built for high-stakes decisions, which demands high-stakes responsibility with your data. We do not sell your personal data. We do not use your Prompts to train our own models without your consent.</blockquote>

  <h2>1. Introduction and Data Controller</h2>
  <p>INS Sales and Solutions FZE LLC (Dubai, UAE) is the data controller of the LLM Fusion platform. Contact: chief@llmfusion.app.</p>

  <h2>2. Scope</h2>
  <p>This policy applies to all visitors, registered account holders, developers, enterprise customers, job applicants, and newsletter subscribers.</p>

  <h2>3. Information We Collect</h2>
  <p>Account data (name, email, password); billing data (processed by Stripe); API usage logs; session data; error logs. See full policy for the complete data table.</p>

  <h2>4. Prompt and Output Data</h2>
  <p>Prompts are transmitted to third-party Model Providers. Default retention: 30 days. Any customer may request Zero-Retention Mode. We do not sell prompt data.</p>

  <h2>5. Cookies and Tracking</h2>
  <p>Strictly necessary cookies, privacy-first analytics, and preference cookies. No behavioral advertising cookies or retargeting pixels.</p>

  <h2>6. Legal Basis (GDPR)</h2>
  <p>Contract performance, legitimate interests, legal obligation, and consent.</p>

  <h2>7. How We Use Information</h2>
  <p>Service delivery, service improvement, legal and security purposes, and communications.</p>

  <h2>8. Data Sharing</h2>
  <p>Shared with AI Model Providers (for service delivery), Stripe (payments), cloud infrastructure, and support platforms. We do not sell personal data.</p>

  <h2>9. International Transfers</h2>
  <p>Standard Contractual Clauses (SCCs), EU-US Data Privacy Framework, and UK IDTA for cross-border transfers.</p>

  <h2>10. Data Retention</h2>
  <p>Account data: life of account + 3 years. Billing: 7 years. Prompts: 30 days default. API logs: 90 days.</p>

  <h2>11. Your Rights</h2>
  <p>Access, rectification, erasure, restriction, portability, objection, opt-out of sale, and automated decision-making rights. Contact chief@llmfusion.app.</p>

  <h2>12. California Residents (CCPA/CPRA)</h2>
  <p>Right to know, delete, correct, opt-out of sale/sharing, limit sensitive info use, and non-discrimination.</p>

  <h2>13. EU/EEA Residents (GDPR)</h2>
  <p>DPO available at chief@llmfusion.app. Right to lodge complaints with supervisory authorities.</p>

  <h2>14. UAE Residents (PDPL)</h2>
  <p>Compliant with UAE Federal Decree-Law No. 45 of 2021. Contact UAEDO for complaints.</p>

  <h2>15. Children's Privacy</h2>
  <p>Not directed to children under 13 (US) or 16 (EU). We do not knowingly collect data from children.</p>

  <h2>16–19. Additional Provisions</h2>
  <p>Third-party links, security measures (TLS 1.3, AES-256), policy changes with 30-day notice, and contact information.</p>

  <p style="margin-top:24px;"><strong>Contact:</strong> chief@llmfusion.app &nbsp;|&nbsp; INS Sales and Solutions FZE LLC, Al Nahda 2, Dubai, UAE</p>

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Privacy Policy', SITE_URL, path),
];
export default meta;

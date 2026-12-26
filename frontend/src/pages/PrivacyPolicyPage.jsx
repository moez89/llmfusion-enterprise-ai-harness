import { useEffect, useState } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import './LegalDoc.css';

const SECTIONS = [
  { id: 'p1', label: '1. Introduction & Data Controller' },
  { id: 'p2', label: '2. Scope of This Policy' },
  { id: 'p3', label: '3. Information We Collect' },
  { id: 'p4', label: '4. Prompt & Output Data' },
  { id: 'p5', label: '5. Cookies & Tracking' },
  { id: 'p6', label: '6. Legal Basis for Processing' },
  { id: 'p7', label: '7. How We Use Information' },
  { id: 'p8', label: '8. Data Sharing & Disclosure' },
  { id: 'p9', label: '9. International Data Transfers' },
  { id: 'p10', label: '10. Data Retention' },
  { id: 'p11', label: '11. Your Rights' },
  { id: 'p12', label: '12. California Residents' },
  { id: 'p13', label: '13. EU/EEA Residents' },
  { id: 'p14', label: '14. UAE Residents' },
  { id: 'p15', label: "15. Children's Privacy" },
  { id: 'p16', label: '16. Third-Party Links' },
  { id: 'p17', label: '17. Security' },
  { id: 'p18', label: '18. Changes to This Policy' },
  { id: 'p19', label: '19. Contact & DPO' },
];

const SECTION_IDS = SECTIONS.map((s) => s.id);

function useActiveSection(ids) {
  const [active, setActive] = useState(ids[0]);
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActive(entry.target.id);
        });
      },
      { rootMargin: '-20% 0px -75% 0px' }
    );
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (el) observer.observe(el);
    });
    return () => observer.disconnect();
  }, [ids]);
  return active;
}

export default function PrivacyPolicyPage() {
  const active = useActiveSection(SECTION_IDS);

  return (
    <MarketingChrome theme="dark">
      <section className="legal-hero legal-hero--saffron">
        <div className="legal-hero-inner">
          <div className="legal-doc-badge">Legal Document</div>
          <h1>Privacy Policy</h1>
          <div className="legal-hero-meta">
            <span><strong>Effective Date:</strong> July 8, 2026</span>
            <span><strong>Version:</strong> 1.1</span>
            <span><strong>Frameworks:</strong> GDPR · CCPA/CPRA · UAE PDPL · PIPEDA</span>
          </div>
        </div>
      </section>

      <div className="legal-layout">
        <aside className="legal-toc-panel">
          <div className="legal-toc-label">On This Page</div>
          <nav className="legal-toc-nav">
            {SECTIONS.map((s) => (
              <a key={s.id} href={`#${s.id}`} className={active === s.id ? 'is-active' : ''} data-testid="privacy-toc-link">
                {s.label}
              </a>
            ))}
          </nav>
          <div className="legal-related">
            <div className="legal-related-label">Related Policies</div>
            <a href="/terms" data-testid="privacy-related-terms">→ Terms of Service</a>
            <a href="mailto:hello@llmfusion.app" data-testid="privacy-related-contact">→ Security & Trust contact</a>
          </div>
        </aside>

        <main className="legal-content">
          <div className="legal-info-box" style={{ marginBottom: 48 }}>
            <div className="legal-info-label">Our Commitment</div>
            <p>LLM Fusion is built for high-stakes decisions, which demands high-stakes responsibility with your data. This Policy explains exactly what we collect, why we collect it, where it goes, and what rights you have over it. We do not sell your personal data. We do not use your Prompts to train our own models without your consent.</p>
          </div>

          <section className="legal-section" id="p1">
            <div className="legal-sec-num">§ 01</div>
            <h2>Introduction and Data Controller Identity</h2>
            <p>INS Sales and Solutions FZE LLC, operator of the LLM Fusion platform ("Company," "LLM Fusion," "we," "us," or "our"), is the data controller of the LLM Fusion platform, APIs, and related services (collectively, the "Services"). This Privacy Policy ("Policy") describes how we collect, use, share, retain, and protect personal data and other information about you when you visit our website, create an account, use our APIs, or interact with our Services in any way.</p>
            <p>This Policy is designed to comply with the EU General Data Protection Regulation (Regulation 2016/679, "GDPR"), the California Consumer Privacy Act (Cal. Civil Code § 1798.100 et seq., "CCPA") as amended by the California Privacy Rights Act ("CPRA"), the UAE Federal Decree-Law No. 45 of 2021 on Personal Data Protection ("UAE PDPL"), Canada's Personal Information Protection and Electronic Documents Act ("PIPEDA"), and other applicable privacy laws.</p>
            <div className="legal-info-box">
              <div className="legal-info-label">Data Controller Details</div>
              <p>
                <strong>Legal Entity:</strong> INS Sales and Solutions FZE LLC (Dubai, UAE)<br />
                <strong>Registered Address:</strong> Al Nahda 2, Dubai, UAE<br />
                <strong>Principal Contact:</strong> chief@llmfusion.app<br />
                <strong>EU Representative:</strong> Available on request via chief@llmfusion.app<br />
                <strong>Data Protection Officer (DPO):</strong> chief@llmfusion.app
              </p>
            </div>
          </section>

          <section className="legal-section" id="p2">
            <div className="legal-sec-num">§ 02</div>
            <h2>Scope of This Policy</h2>
            <p>This Policy applies to:</p>
            <ul>
              <li>All visitors to the LLM Fusion website and documentation portal;</li>
              <li>All registered account holders;</li>
              <li>Developers integrating the LLM Fusion API into their applications;</li>
              <li>Enterprise customers and their authorized users;</li>
              <li>Job applicants and newsletter subscribers.</li>
            </ul>
            <p>This Policy does not apply to the practices of third-party Model Providers (Anthropic, OpenAI, Google, Mistral, etc.) or OpenRouter, Inc., each of which operates under its own privacy policies. <strong>By submitting Prompts through the Services, you acknowledge that your Prompt data will be transmitted to third-party Model Providers</strong>, as described in Section 4 and Section 8 below.</p>
            <h3>2.1 Customer Data vs. User Data</h3>
            <p>If you are a business ("Customer") using the LLM Fusion API to build products or services for your end users ("End Users"), this Policy governs the Company's treatment of Customer data (information about the Customer organization and its authorized users). The treatment of End User data that Customers transmit through the API is primarily governed by the Customer's own privacy policies and the Data Processing Agreement (DPA) between the Customer and LLM Fusion. Customers are responsible for providing appropriate privacy notices to their End Users.</p>
          </section>

          <section className="legal-section" id="p3">
            <div className="legal-sec-num">§ 03</div>
            <h2>Information We Collect</h2>
            <h3>3.1 Information You Provide Directly</h3>
            <p>We collect information you actively provide when you:</p>
            <ul>
              <li><strong>Create an account:</strong> name, email address, company name (if applicable), country of residence, and password.</li>
              <li><strong>Complete a purchase:</strong> billing name, billing address, and payment card information (processed and stored by our payment processor, Stripe; we do not store card numbers).</li>
              <li><strong>Contact support or legal:</strong> name, email address, and the content of your inquiry.</li>
              <li><strong>Subscribe to communications:</strong> email address and communication preferences.</li>
              <li><strong>Apply for employment:</strong> resume, employment history, and contact information.</li>
            </ul>
            <h3>3.2 Automatically Collected Usage Data</h3>
            <p>When you use the Services, we automatically collect:</p>
            <ul>
              <li><strong>API Usage Logs:</strong> request timestamps, API endpoint called, model configuration selected, token count per call, response time, HTTP status code, and your IP address (used for rate limiting and abuse detection; not stored beyond the retention period in Section 10).</li>
              <li><strong>Session Data:</strong> browser type and version, operating system, device type, screen resolution, language preferences, and referring URL.</li>
              <li><strong>Error Logs:</strong> technical error codes and stack traces, used to debug the Services.</li>
              <li><strong>Dashboard Activity:</strong> feature interactions, navigation paths, and time spent in the web dashboard.</li>
            </ul>
            <h3>3.3 Information from Third Parties</h3>
            <p>We may receive information about you from third-party sources, including: (a) payment processors (Stripe) confirming successful or failed payments; (b) identity verification services used during account onboarding; (c) analytics providers (as disclosed in Section 5); and (d) publicly available sources for business contact information in enterprise sales contexts.</p>

            <table className="legal-table">
              <thead>
                <tr><th>Category</th><th>Examples</th><th>Purpose</th><th>Retention</th></tr>
              </thead>
              <tbody>
                <tr><td>Account Data</td><td>Name, email, password hash</td><td>Authentication, support</td><td>Life of account + 3 yrs</td></tr>
                <tr><td>Billing Data</td><td>Billing address, last 4 digits</td><td>Payment processing, invoicing</td><td>7 years (tax law)</td></tr>
                <tr><td>API Log Data</td><td>IP address, token counts, timestamps</td><td>Rate limiting, abuse detection</td><td>90 days</td></tr>
                <tr><td>Prompt Data</td><td>User Prompts (if retention enabled)</td><td>Service delivery, error debugging</td><td>30 days (default) — see §4</td></tr>
                <tr><td>Analytics Data</td><td>Page views, feature usage (anonymized)</td><td>Product improvement</td><td>26 months</td></tr>
                <tr><td>Support Data</td><td>Support ticket content, email</td><td>Customer support</td><td>3 years from ticket close</td></tr>
              </tbody>
            </table>
          </section>

          <section className="legal-section" id="p4">
            <div className="legal-sec-num">§ 04</div>
            <h2>Prompt and Output Data</h2>
            <p>This section requires particular attention because it describes how the core content you submit to LLM Fusion — your Prompts — is handled.</p>
            <h3>4.1 Transmission to Model Providers</h3>
            <p>When you submit a Prompt, LLM Fusion routes it to multiple third-party Model Providers (including those accessible via OpenRouter, Inc.) for processing. <strong>Your Prompts are transmitted to external AI providers as a necessary part of delivering the Service.</strong> Each Model Provider processes your Prompt under its own privacy policy and terms of use. The Company uses commercially reasonable efforts to ensure that Model Providers do not use your Prompts to train their production models, but the Company cannot guarantee this for all providers or all model versions, particularly for free-tier models. By using the Services, you acknowledge and consent to this transmission.</p>
            <h3>4.2 Default Prompt Retention Policy</h3>
            <p>By default, the Company retains Prompt and Output data for a period of <strong>thirty (30) days</strong> from the date of the API call. This retention period enables: (a) debugging and error resolution; (b) per-session context for multi-turn conversations; and (c) audit logging for your account dashboard. After thirty (30) days, Prompt and Output data is automatically purged from our active systems. Residual copies in backup systems are overwritten within an additional thirty (30) days in the normal course of backup rotation.</p>
            <h3>4.3 Zero-Retention Mode (on request)</h3>
            <p>Any customer may request Zero-Retention Mode by contacting support in writing, under which Prompts and Outputs are not stored by the Company beyond the technical minimum required for response delivery (typically milliseconds). The Company cannot guarantee that Model Providers operating under Zero-Retention Mode do not retain data independently under their own policies.</p>
            <h3>4.4 No Sale of Prompt Data</h3>
            <p>The Company does not sell, rent, or commercially transfer your Prompt data or Outputs to third parties for advertising, data brokering, or any purpose other than service delivery.</p>
            <h3>4.5 Aggregated Analytics</h3>
            <p>The Company may use <strong>aggregated, anonymized, and de-identified</strong> statistics derived from platform usage (e.g., "users ask X% of questions about code generation") to improve the Services and for marketing and research purposes. Such aggregated data cannot be used to identify you individually.</p>
            <h3>4.6 Prompt Content Warnings</h3>
            <div className="legal-warn-box">
              <div className="legal-warn-label">Important Notice</div>
              <p>Do not submit Prompts containing medical records (PHI), payment card numbers, Social Security or national ID numbers, passwords or private keys, or any other sensitive personal data unless you have entered into a Data Processing Agreement with the Company. The Company is not responsible for the consequences of submitting such data in violation of the Terms of Service.</p>
            </div>
          </section>

          <section className="legal-section" id="p5">
            <div className="legal-sec-num">§ 05</div>
            <h2>Cookies and Tracking Technologies</h2>
            <h3>5.1 Categories of Cookies</h3>
            <p>The Company uses the following categories of cookies on its website and web dashboard:</p>
            <ul>
              <li><strong>Strictly Necessary Cookies:</strong> Essential for the operation of the Services (authentication, session management, CSRF protection). These cannot be disabled without affecting Service functionality.</li>
              <li><strong>Analytics Cookies:</strong> Used to understand how users interact with the Services (e.g., PostHog, configured for privacy-first analytics and hosted in the EU). These are set only after you accept the analytics consent banner, and the only account identifier attached to analytics events is your internal user ID — never your email address or display name.</li>
              <li><strong>Preference Cookies:</strong> Store your preferences (theme selection, dashboard layout). These are functional and improve your experience but are not required.</li>
            </ul>
            <p>The Company does not use behavioral advertising cookies, third-party retargeting pixels, or cookies from social media platforms to track you across the web.</p>
            <h3>5.2 Cookie Consent</h3>
            <p>On your first visit, you will be presented with a cookie consent banner. Strictly necessary cookies do not require consent. Analytics are not loaded at all until you accept: declining (or ignoring) the banner means the analytics SDK is never initialized. You may withdraw consent at any time by clearing this site&rsquo;s stored data in your browser, which stops analytics immediately and presents the consent banner again on your next visit.</p>
            <h3>5.3 Do Not Track</h3>
            <p>The Company respects the Do Not Track (DNT) browser signal and the Global Privacy Control (GPC) signal. When either is detected, analytics are not activated on your session and no consent banner is shown &mdash; the signal is treated as a decline.</p>
            <h3>5.4 Error Monitoring</h3>
            <p>Separately from analytics, the Company operates error and performance monitoring (Sentry) under its legitimate interest in keeping the Services secure and functional. Session replays are captured only when an error occurs, with all text and media masked, and the only account data attached is your internal user ID.</p>
          </section>

          <section className="legal-section" id="p6">
            <div className="legal-sec-num">§ 06</div>
            <h2>Legal Basis for Processing (GDPR)</h2>
            <p>For individuals in the European Union and European Economic Area, the Company relies on the following legal bases under Article 6 of the GDPR:</p>
            <ul>
              <li><strong>Contract Performance (Article 6(1)(b)):</strong> Processing of account data, billing data, API log data, and Prompt data as strictly necessary to deliver the Services you have contracted for.</li>
              <li><strong>Legitimate Interests (Article 6(1)(f)):</strong> Processing for fraud detection, security monitoring, abuse prevention, product improvement using anonymized analytics, and business communications about service updates. The Company has conducted legitimate interests assessments (LIAs) for each of these purposes and has determined that our interests do not override your fundamental rights and freedoms.</li>
              <li><strong>Legal Obligation (Article 6(1)(c)):</strong> Processing required by applicable law, including financial record retention, regulatory compliance, and responding to lawful legal process.</li>
              <li><strong>Consent (Article 6(1)(a)):</strong> Analytics cookies, marketing emails, and certain research uses of aggregated data. You may withdraw consent at any time without affecting the lawfulness of processing before withdrawal.</li>
            </ul>
            <p>For special category data (Article 9 GDPR), the Company relies on explicit consent or, where applicable, the substantial public interest basis for research purposes, subject to appropriate safeguards.</p>
          </section>

          <section className="legal-section" id="p7">
            <div className="legal-sec-num">§ 07</div>
            <h2>How We Use Your Information</h2>
            <p>We use the information we collect for the following purposes:</p>
            <h3>Service Delivery</h3>
            <ul>
              <li>Authenticate your identity and manage your account;</li>
              <li>Process and route Prompts through the Council mechanism;</li>
              <li>Generate, store, and deliver Outputs;</li>
              <li>Manage API access, enforce rate limits, and detect abuse;</li>
              <li>Process payments and manage billing.</li>
            </ul>
            <h3>Service Improvement</h3>
            <ul>
              <li>Analyze anonymized usage patterns to improve the Council Methodology;</li>
              <li>Conduct research to improve AI output quality, latency, and reliability;</li>
              <li>Debug technical issues using error logs and support requests;</li>
              <li>Develop new features based on aggregate usage data.</li>
            </ul>
            <h3>Legal and Security</h3>
            <ul>
              <li>Comply with legal obligations and respond to lawful legal process;</li>
              <li>Detect, investigate, and prevent fraud, abuse, and security incidents;</li>
              <li>Enforce the Terms of Service and Acceptable Use Policy;</li>
              <li>Establish, exercise, or defend legal claims.</li>
            </ul>
            <h3>Communications</h3>
            <ul>
              <li>Send transactional communications (receipts, invoices, security alerts);</li>
              <li>Send product updates and API deprecation notices to account holders;</li>
              <li>Send marketing communications where you have opted in (with clear opt-out mechanism in every email).</li>
            </ul>
          </section>

          <section className="legal-section" id="p8">
            <div className="legal-sec-num">§ 08</div>
            <h2>Data Sharing and Disclosure</h2>
            <h3>8.1 Third-Party Service Providers</h3>
            <p>The Company shares data with the following categories of trusted third-party service providers who process data on the Company's behalf under contractual obligations consistent with this Policy:</p>
            <ul>
              <li><strong>AI Model Providers & OpenRouter:</strong> Necessary for processing Prompts. See Section 4.</li>
              <li><strong>Payment Processors (Stripe, Inc.):</strong> Process payment card data under PCI DSS compliance. The Company does not receive or store full card numbers.</li>
              <li><strong>Cloud Infrastructure (AWS, GCP, or equivalent):</strong> Host the Company's application, databases, and API infrastructure. Data is stored in US-based data centers by default, with EU hosting available under custom DPA.</li>
              <li><strong>Customer Support Platform:</strong> Stores support ticket history. Used only for the purpose of resolving your support requests.</li>
              <li><strong>Email Delivery (Transactional):</strong> Processes email addresses for delivery of receipts, alerts, and product communications.</li>
              <li><strong>Privacy-First Analytics:</strong> Aggregated, anonymized website and dashboard analytics.</li>
            </ul>
            <h3>8.2 Business Transfers</h3>
            <p>In the event of a merger, acquisition, corporate reorganization, sale of assets, or bankruptcy, your personal data may be transferred to the acquiring entity as part of the transaction. The Company will provide notice of any such transfer and the opportunity to delete your account before your data is transferred to an entity with materially different privacy practices.</p>
            <h3>8.3 Legal Process and Government Requests</h3>
            <p>The Company may disclose personal data in response to a lawful subpoena, court order, regulatory demand, or governmental request. The Company will: (a) review all such requests for legal sufficiency; (b) notify you of the request to the extent permitted by law; and (c) challenge overly broad requests through appropriate legal channels. The Company publishes transparency reports annually detailing the volume and nature of legal process requests received.</p>
            <h3>8.4 No Sale of Personal Data</h3>
            <p><strong>The Company does not sell, rent, or commercially license your personal data to any third party for advertising, marketing, or any other commercial purpose.</strong> This applies to Prompt data, account data, and any other personal data collected through the Services.</p>
            <h3>8.5 Aggregated and De-Identified Data</h3>
            <p>The Company may share aggregated, anonymized, and de-identified data that cannot reasonably be used to identify you with third parties for research, marketing, or analytical purposes without restriction.</p>
          </section>

          <section className="legal-section" id="p9">
            <div className="legal-sec-num">§ 09</div>
            <h2>International Data Transfers</h2>
            <h3>9.1 Transfer Mechanisms</h3>
            <p>The Services are operated from the United Arab Emirates with cloud infrastructure in multiple regions. If you are located in the European Union, European Economic Area, United Kingdom, or other jurisdictions with data transfer restrictions, your personal data will be transferred to the UAE and, through Model Providers, potentially to other countries where such providers maintain infrastructure.</p>
            <p>For transfers from the EU/EEA, the Company relies on the following mechanisms under Chapter V of the GDPR:</p>
            <ul>
              <li><strong>Standard Contractual Clauses (SCCs):</strong> The Company uses the European Commission's standard contractual clauses (Commission Implementing Decision (EU) 2021/914) for transfers to third-party processors in non-adequate countries. Relevant SCCs are available upon request at chief@llmfusion.app.</li>
              <li><strong>EU-US Data Privacy Framework:</strong> Where sub-processors are certified under the EU-US Data Privacy Framework, such certification provides an additional transfer mechanism for onward transfers.</li>
              <li><strong>UK International Data Transfer Agreements (IDTA):</strong> For transfers from the United Kingdom, the Company relies on the UK IDTA or the Addendum to the EU SCCs.</li>
            </ul>
            <h3>9.2 Sub-Processor Transfers</h3>
            <p>The Company maintains a list of sub-processors (including Model Providers and infrastructure providers) who may receive personal data. This list is available on request from chief@llmfusion.app and is updated when new sub-processors are added. Enterprise customers will receive thirty (30) days' notice before a new sub-processor is added, during which they may object in accordance with the applicable Data Processing Agreement.</p>
          </section>

          <section className="legal-section" id="p10">
            <div className="legal-sec-num">§ 10</div>
            <h2>Data Retention</h2>
            <p>The Company retains personal data only for as long as necessary to fulfill the purposes described in this Policy, or as required by Applicable Law. Key retention periods:</p>
            <ul>
              <li><strong>Account Data:</strong> Retained for the lifetime of your account and for three (3) years after account deletion, to support any post-termination legal claims or regulatory inquiries.</li>
              <li><strong>Billing and Financial Records:</strong> Retained for seven (7) years as required by applicable UAE and other tax laws.</li>
              <li><strong>Prompt and Output Data:</strong> Thirty (30) days by default (any customer may request Zero-Retention Mode). See Section 4.2.</li>
              <li><strong>API Log Data (excluding Prompt content):</strong> Ninety (90) days for security and abuse detection purposes.</li>
              <li><strong>Support Ticket Data:</strong> Three (3) years from ticket closure.</li>
              <li><strong>Marketing Preferences:</strong> Until you opt out or withdraw consent, plus three (3) years to demonstrate compliance.</li>
              <li><strong>Legal Hold Data:</strong> Retained for the duration of any pending litigation, regulatory investigation, or governmental inquiry, regardless of otherwise applicable retention periods.</li>
            </ul>
            <p>Upon expiration of the applicable retention period, data is deleted or anonymized using industry-standard secure deletion methods. Residual copies in backup systems are overwritten within sixty (60) days of the deletion event in the normal course of backup rotation.</p>
          </section>

          <section className="legal-section" id="p11">
            <div className="legal-sec-num">§ 11</div>
            <h2>Your Privacy Rights</h2>
            <p>Depending on your jurisdiction, you may have the following rights with respect to your personal data. To exercise any of these rights, please submit a verifiable request to <strong>chief@llmfusion.app</strong> or through the Rights Request portal in your account dashboard.</p>
            <div className="legal-rights-grid">
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Access</div>
                <p>Request a copy of the personal data we hold about you, and information about how it is processed.</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Rectification</div>
                <p>Request correction of inaccurate or incomplete personal data. Most account data can be updated directly in your dashboard.</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Erasure</div>
                <p>Request deletion of your personal data ("right to be forgotten"), subject to legal obligations requiring retention.</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Restriction</div>
                <p>Request that processing of your data be restricted in certain circumstances (e.g., while accuracy is contested).</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Portability</div>
                <p>Receive your personal data in a structured, commonly used, machine-readable format (GDPR, CCPA).</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Object</div>
                <p>Object to processing based on legitimate interests, including for direct marketing purposes.</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Right to Opt-Out of Sale</div>
                <p>Opt out of the "sale" or "sharing" of personal data. Note: the Company does not sell personal data (§8.4).</p>
              </div>
              <div className="legal-right-card">
                <div className="legal-right-card-title">Automated Decision-Making</div>
                <p>Rights related to automated profiling and decisions that produce legal or similarly significant effects.</p>
              </div>
            </div>
            <h3>11.1 Response Timeframes</h3>
            <p>The Company will respond to verifiable rights requests within thirty (30) calendar days of receipt. Where requests are complex or numerous, the Company may extend this period by an additional sixty (60) days with written notice of the extension and the reasons for delay. The Company will not charge a fee for responding to rights requests unless they are manifestly unfounded or excessive.</p>
            <h3>11.2 Verification</h3>
            <p>To protect your privacy, the Company must verify your identity before processing rights requests. For account holders, verification is typically performed by confirming access to the registered email address or account credentials. The Company may request additional verification for high-risk requests (such as data deletion).</p>
          </section>

          <section className="legal-section" id="p12">
            <div className="legal-sec-num">§ 12</div>
            <h2>California Residents — CCPA/CPRA Supplement</h2>
            <h3>12.1 California Privacy Rights</h3>
            <p>If you are a resident of California, you have additional rights under the California Consumer Privacy Act ("CCPA") as amended by the California Privacy Rights Act ("CPRA"), effective January 1, 2023:</p>
            <ul>
              <li><strong>Right to Know:</strong> The right to know about the categories and specific pieces of personal information collected about you, the categories of sources, the business or commercial purposes for collection, and the categories of third parties with whom it is shared.</li>
              <li><strong>Right to Delete:</strong> The right to request deletion of personal information, subject to certain exceptions.</li>
              <li><strong>Right to Correct:</strong> The right to request correction of inaccurate personal information.</li>
              <li><strong>Right to Opt-Out of Sale or Sharing:</strong> The right to opt out of the "sale" or "sharing" of your personal information for cross-context behavioral advertising. <strong>The Company does not sell or share personal information for advertising purposes.</strong></li>
              <li><strong>Right to Limit Sensitive Information Use:</strong> The right to limit the use and disclosure of sensitive personal information to uses necessary to provide the Services.</li>
              <li><strong>Right to Non-Discrimination:</strong> The right not to receive discriminatory treatment for exercising your CCPA rights.</li>
            </ul>
            <h3>12.2 Authorized Agent</h3>
            <p>You may designate an authorized agent to submit a rights request on your behalf. The Company may require written proof of the agent's authorization and will verify the identity of the consumer independently before processing requests submitted by authorized agents.</p>
            <h3>12.3 Shine the Light</h3>
            <p>California Civil Code § 1798.83 ("Shine the Light") permits California residents to request information about personal information disclosed to third parties for direct marketing purposes. The Company does not share personal information with third parties for direct marketing purposes. California residents may contact chief@llmfusion.app for a confirmation of this practice.</p>
          </section>

          <section className="legal-section" id="p13">
            <div className="legal-sec-num">§ 13</div>
            <h2>EU and EEA Residents — GDPR Supplement</h2>
            <h3>13.1 Data Protection Officer</h3>
            <p>The Company has appointed a Data Protection Officer (DPO) who can be contacted at <strong>chief@llmfusion.app</strong> or by postal mail at the Company's registered address (Attn: Data Protection Officer). The DPO is responsible for overseeing the Company's compliance with applicable data protection law and serves as a point of contact for supervisory authorities.</p>
            <h3>13.2 Supervisory Authority</h3>
            <p>If you are in the EU/EEA and believe that the Company's processing of your personal data violates the GDPR, you have the right to lodge a complaint with your local supervisory authority. A list of EU supervisory authorities is available at <a href="https://edpb.europa.eu/about-edpb/about-edpb/members_en" target="_blank" rel="noreferrer">edpb.europa.eu</a>. As the Company is not established in the EU, EU/EEA data subjects may contact the supervisory authority in their member state of residence.</p>
            <h3>13.3 EU Representative</h3>
            <p>As required by Article 27 of the GDPR, the Company has designated an EU representative who may be contacted via chief@llmfusion.app. EU data subjects may contact the EU Representative for matters relating to the processing of their personal data.</p>
            <h3>13.4 GDPR Automated Decision-Making</h3>
            <p>The Company does not make solely automated decisions (including profiling) that produce legal effects or similarly significant effects concerning you. Account suspension and fraud detection algorithms involve human review before consequential actions are taken.</p>
          </section>

          <section className="legal-section" id="p14">
            <div className="legal-sec-num">§ 14</div>
            <h2>UAE Residents — PDPL Supplement</h2>
            <p>If you are a resident of the United Arab Emirates, the Company processes your personal data in compliance with UAE Federal Decree-Law No. 45 of 2021 on Personal Data Protection ("UAE PDPL") and its Executive Regulations. As the Company is established in the UAE, the PDPL applies to all processing carried out under this Policy.</p>
            <h3>14.1 UAE Data Subject Rights</h3>
            <p>UAE residents have the following rights under the PDPL: (a) the right to be informed about the processing of personal data; (b) the right to access personal data held; (c) the right to request correction of inaccurate data; (d) the right to request destruction of personal data no longer needed; (e) the right to restrict processing in certain circumstances; and (f) the right to object to processing based on legitimate interests.</p>
            <h3>14.2 Cross-Border Transfers</h3>
            <p>Transfers of UAE resident personal data outside the UAE are conducted under Article 22 of the UAE PDPL, with appropriate safeguards. The Company maintains data transfer agreements with all sub-processors receiving UAE resident personal data.</p>
            <h3>14.3 UAE Regulatory Authority</h3>
            <p>UAE residents may contact the UAE Data Office (UAEDO) to raise complaints regarding the processing of their personal data. Contact information for the UAEDO is available at <strong>uaedataoffice.ae</strong>.</p>
          </section>

          <section className="legal-section" id="p15">
            <div className="legal-sec-num">§ 15</div>
            <h2>Children's Privacy</h2>
            <p>The Services are not directed to or intended for use by children under the age of thirteen (13) in the United States, or under the age of sixteen (16) in the European Union and countries applying equivalent age thresholds. The Company does not knowingly collect personal data from children below the applicable age threshold.</p>
            <p>If the Company becomes aware that personal data has been collected from a child below the applicable age threshold without verifiable parental consent, the Company will take prompt steps to delete such data. If you believe the Company has inadvertently collected personal data from a child, please contact <strong>chief@llmfusion.app</strong> immediately.</p>
          </section>

          <section className="legal-section" id="p16">
            <div className="legal-sec-num">§ 16</div>
            <h2>Third-Party Links and Services</h2>
            <p>The Services may contain links to third-party websites, documentation hosted by Model Providers, or integrated tools. The Company is not responsible for the privacy practices or content of such third-party services. We encourage you to review the privacy policies of any third-party service before submitting personal data to it. The inclusion of a link or integration in the Services does not constitute an endorsement of the third party's privacy practices.</p>
          </section>

          <section className="legal-section" id="p17">
            <div className="legal-sec-num">§ 17</div>
            <h2>Security Measures</h2>
            <p>The Company implements technical and organizational security measures designed to protect personal data against unauthorized access, disclosure, alteration, and destruction. Key measures include encryption in transit (TLS 1.3) and at rest (AES-256), access controls based on the principle of least privilege, multi-factor authentication for all internal systems, regular security audits and penetration testing, and a documented incident response procedure. For details, contact <a href="mailto:hello@llmfusion.app">hello@llmfusion.app</a>.</p>
            <p>While the Company takes commercially reasonable measures to protect your data, no security system is impenetrable. In the event of a data breach affecting your personal data, the Company will notify affected individuals and relevant supervisory authorities within the timeframes required by Applicable Law (72 hours under GDPR where the breach is likely to result in a risk to your rights and freedoms).</p>
          </section>

          <section className="legal-section" id="p18">
            <div className="legal-sec-num">§ 18</div>
            <h2>Changes to This Privacy Policy</h2>
            <p>The Company reserves the right to update this Privacy Policy at any time to reflect changes in the Services, business practices, or Applicable Law. For material changes, the Company will: (a) post the updated Policy at a permanent URL with the new effective date; (b) send an email notification to all registered account holders at least thirty (30) days before the changes take effect; and (c) display a prominent in-app banner for the first seven (7) days after the change is published.</p>
            <p>Your continued use of the Services after the effective date of a material change constitutes your acceptance of the updated Privacy Policy. If you do not accept the updated Privacy Policy, you must stop using the Services and delete your account before the effective date. For non-material changes (such as clarifications or corrections), we may update the Policy without prior notice.</p>
          </section>

          <section className="legal-section" id="p19">
            <div className="legal-sec-num">§ 19</div>
            <h2>Contact and Data Protection Officer</h2>
            <p>For questions, requests, or complaints regarding this Privacy Policy or the Company's data practices, please contact:</p>
            <div className="legal-info-box" style={{ marginTop: 16 }}>
              <div className="legal-info-label">Privacy Contacts</div>
              <p>
                <strong>General Privacy Inquiries:</strong> chief@llmfusion.app<br />
                <strong>Data Protection Officer:</strong> chief@llmfusion.app<br />
                <strong>Data Subject Rights Requests:</strong> chief@llmfusion.app or via the account dashboard<br />
                <strong>Legal/Regulatory Notices:</strong> chief@llmfusion.app<br />
                <strong>Postal Address:</strong> INS Sales and Solutions FZE LLC, Attn: Data Privacy, Al Nahda 2, Dubai, UAE<br />
                <strong>EU Representative:</strong> Available on request via chief@llmfusion.app
              </p>
            </div>
            <p style={{ marginTop: 20 }}>The Company aims to respond to all privacy inquiries within five (5) business days and to complete rights requests within the statutory timeframes applicable in your jurisdiction. If you are not satisfied with our response, you have the right to lodge a complaint with your local data protection supervisory authority.</p>
          </section>
        </main>
      </div>
    </MarketingChrome>
  );
}

import { useEffect, useState } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import './LegalDoc.css';

const SECTIONS = [
  { id: 's1', label: '1. Agreement to Terms' },
  { id: 's2', label: '2. Definitions' },
  { id: 's3', label: '3. Eligibility & Accounts' },
  { id: 's4', label: '4. License Grant' },
  { id: 's5', label: '5. Acceptable Use Policy' },
  { id: 's6', label: '6. Prohibited Conduct' },
  { id: 's7', label: '7. AI Services & Outputs' },
  { id: 's8', label: '8. EU AI Act Compliance' },
  { id: 's9', label: '9. API Access & Rate Limits' },
  { id: 's10', label: '10. Intellectual Property' },
  { id: 's11', label: '11. User Content' },
  { id: 's12', label: '12. Fees, Billing & Payment' },
  { id: 's13', label: '13. Refunds & Credits' },
  { id: 's14', label: '14. Free Tier & Trials' },
  { id: 's15', label: '15. Third-Party Services' },
  { id: 's16', label: '16. Confidentiality' },
  { id: 's17', label: '17. Disclaimer of Warranties' },
  { id: 's18', label: '18. Limitation of Liability' },
  { id: 's19', label: '19. Indemnification' },
  { id: 's20', label: '20. Termination' },
  { id: 's21', label: '21. Governing Law' },
  { id: 's22', label: '22. Dispute Resolution' },
  { id: 's23', label: '23. Class Action Waiver' },
  { id: 's24', label: '24. Modifications' },
  { id: 's25', label: '25. General Provisions' },
  { id: 's26', label: '26. Contact Information' },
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

export default function TermsOfServicePage() {
  const active = useActiveSection(SECTION_IDS);

  return (
    <MarketingChrome theme="dark">
      <section className="legal-hero legal-hero--charcoal">
        <div className="legal-hero-inner">
          <div className="legal-doc-badge">Legal Document</div>
          <h1>Terms of Service</h1>
          <div className="legal-hero-meta">
            <span><strong>Effective Date:</strong> July 8, 2026</span>
            <span><strong>Version:</strong> 1.2</span>
            <span><strong>Governing Law:</strong> Dubai, UAE</span>
          </div>
        </div>
      </section>

      <div className="legal-layout">
        <aside className="legal-toc-panel">
          <div className="legal-toc-label">On This Page</div>
          <nav className="legal-toc-nav">
            {SECTIONS.map((s) => (
              <a key={s.id} href={`#${s.id}`} className={active === s.id ? 'is-active' : ''} data-testid="terms-toc-link">
                {s.label}
              </a>
            ))}
          </nav>
          <div className="legal-related">
            <div className="legal-related-label">Related Policies</div>
            <a href="/privacy" data-testid="terms-related-privacy">→ Privacy Policy</a>
            <a href="mailto:hello@llmfusion.app" data-testid="terms-related-contact">→ Security & Trust contact</a>
          </div>
        </aside>

        <main className="legal-content">
          <div className="legal-warn-box" style={{ marginBottom: 48 }}>
            <div className="legal-warn-label">Read Carefully</div>
            <p>This Terms of Service Agreement ("Agreement") is a legally binding contract between you and INS Sales and Solutions FZE LLC. Please read it carefully before using any part of the Service. By accessing or using the Service, you unconditionally agree to be bound by this Agreement.</p>
          </div>

          <section className="legal-section" id="s1">
            <div className="legal-sec-num">§ 01</div>
            <h2>Agreement to Terms</h2>
            <p>These Terms of Service ("Terms," "Agreement") constitute a legally binding agreement between you, individually or as an authorized representative of a legal entity ("User," "you," or "your"), and INS Sales and Solutions FZE LLC, a free zone limited liability company organized and existing under the laws of the Emirate of Dubai, United Arab Emirates ("Company," "LLM Fusion," "we," "us," or "our"), governing your access to and use of the LLM Fusion platform, application programming interfaces, documentation, software, and related services (collectively, the "Services").</p>
            <p><strong>BY CLICKING "I AGREE," CREATING AN ACCOUNT, OR ACCESSING OR USING ANY PART OF THE SERVICES, YOU REPRESENT THAT YOU HAVE READ, UNDERSTOOD, AND AGREE TO BE BOUND BY THESE TERMS IN THEIR ENTIRETY.</strong> If you do not agree to these Terms, you are not permitted to access or use the Services.</p>
            <p>If you are entering into these Terms on behalf of a company, organization, or other legal entity, you represent and warrant that you have the full authority to bind such entity to these Terms, and all references to "you" and "your" shall refer to both you individually and such entity. If you do not have such authority, you must not accept these Terms or use the Services on behalf of the entity.</p>
            <p>These Terms incorporate by reference the Company's <a href="/privacy">Privacy Policy</a>, which together with these Terms forms the entire agreement between you and the Company regarding the Services.</p>
          </section>

          <section className="legal-section" id="s2">
            <div className="legal-sec-num">§ 02</div>
            <h2>Definitions</h2>
            <p>As used throughout this Agreement, the following capitalized terms shall have the meanings set forth below:</p>
            <dl className="legal-defs">
              <dt>"API"</dt><dd>The application programming interface provided by the Company that enables programmatic access to the Services, including all associated endpoints, authentication mechanisms, and documentation.</dd>
              <dt>"Applicable Law"</dt><dd>All federal, state, local, and international laws, regulations, rules, directives, orders, and guidelines applicable to a party's activities under this Agreement, including without limitation data protection laws, artificial intelligence regulations, export control laws, and financial regulations.</dd>
              <dt>"Chairman"</dt><dd>The designated large language model appointed by the Company or User to synthesize individual model responses into a final Council Output.</dd>
              <dt>"Company IP"</dt><dd>All intellectual property owned by or licensed to the Company, including but not limited to the Services, Council Methodology, software code, algorithms, trademarks, trade secrets, and all related documentation.</dd>
              <dt>"Council"</dt><dd>The multi-model deliberation process proprietary to LLM Fusion, in which multiple LLMs independently respond to a Prompt, anonymously evaluate each other's responses, and produce a synthesized Output via a Chairman model.</dd>
              <dt>"Council Methodology"</dt><dd>The Company's proprietary orchestration technique, including prompt distribution, anonymous peer review, confidence scoring, and synthesis processes, as may be modified from time to time.</dd>
              <dt>"Credits"</dt><dd>Prepaid units of service, where one (1) Credit corresponds to one United States cent (US$0.01) of usage at the Company's published Pay-As-You-Go rates. Credits may be acquired by prepaid purchase through the Company's billing portal or granted by the Company as promotional or service credits, and may be applied toward the cost of API calls and Council sessions.</dd>
              <dt>"Documentation"</dt><dd>Technical documentation, user guides, API references, and other materials made available by the Company to Users.</dd>
              <dt>"Model Provider"</dt><dd>Any third-party artificial intelligence company whose LLMs are accessible through the Services, including without limitation Anthropic, PBC; OpenAI, LLC; Google LLC; Meta Platforms, Inc.; Mistral AI SAS; and others.</dd>
              <dt>"Output"</dt><dd>Any content, data, text, code, analysis, recommendation, or other information generated by the Services in response to a Prompt, including individual model responses, peer review scores, confidence indicators, and Chairman synthesis.</dd>
              <dt>"Plan"</dt><dd>The Company's pay-as-you-go service, as described on the Company's pricing page, under which the User prepays Credits and consumes them as the Services are used. The Company does not offer subscription tiers.</dd>
              <dt>"Prompt"</dt><dd>Any query, instruction, content, data, or other input submitted by the User to the Services for processing by the Council.</dd>
              <dt>"Services"</dt><dd>The LLM Fusion platform, APIs, web interfaces, documentation, software, and all related products and services provided by the Company, as may be modified, updated, or supplemented from time to time.</dd>
              <dt>"User Content"</dt><dd>All Prompts, data, text, files, and other materials submitted by the User to or through the Services.</dd>
            </dl>
          </section>

          <section className="legal-section" id="s3">
            <div className="legal-sec-num">§ 03</div>
            <h2>Eligibility and Account Registration</h2>
            <h3>3.1 Eligibility</h3>
            <p>You must be at least eighteen (18) years of age, or the age of majority in your jurisdiction if higher, to access or use the Services. By using the Services, you represent and warrant that you meet this eligibility requirement. The Company reserves the right to request proof of age and to terminate accounts where this requirement is not satisfied.</p>
            <h3>3.2 Account Registration</h3>
            <p>To access most features of the Services, you must create an account. You agree to: (a) provide accurate, current, and complete information during the registration process; (b) maintain and promptly update your account information to keep it accurate, current, and complete; (c) maintain the security and confidentiality of your account credentials, including your API keys and passwords; (d) accept responsibility for all activities that occur under your account; (e) promptly notify the Company of any unauthorized access to or use of your account.</p>
            <h3>3.3 API Keys</h3>
            <p>The Company will issue one or more API keys to you upon account creation. You are solely responsible for maintaining the confidentiality and security of your API keys. You must not share, publish, embed in client-side code, or otherwise disclose your API keys to unauthorized parties. The Company shall have no liability for any loss or damage arising from unauthorized use of your API keys resulting from your failure to maintain their confidentiality. In the event of suspected unauthorized access, you must immediately rotate or revoke the affected API key through your account dashboard and notify the Company.</p>
            <h3>3.4 Single Account Policy</h3>
            <p>One account may be used by multiple authorized users within an organization. Creating multiple accounts to circumvent usage limits, rate limits, or access the welcome credit grant more than once is strictly prohibited and may result in immediate termination of all associated accounts.</p>
            <h3>3.5 Account Verification</h3>
            <p>The Company reserves the right to verify the identity and legitimacy of any account holder and to require additional documentation before or after account activation. The Company may refuse to create, or may suspend, accounts that cannot be adequately verified.</p>
          </section>

          <section className="legal-section" id="s4">
            <div className="legal-sec-num">§ 04</div>
            <h2>License Grant and Restrictions</h2>
            <h3>4.1 License to Use</h3>
            <p>Subject to your continued compliance with these Terms and payment of all applicable fees, the Company grants you a limited, non-exclusive, non-transferable, non-sublicensable, revocable license to access and use the Services solely for your lawful internal business purposes or personal use, in accordance with the Documentation and subject to the usage limitations applicable to your account.</p>
            <h3>4.2 API License</h3>
            <p>If you access the Services via the API, the license granted in Section 4.1 additionally permits you to integrate the API into your own software applications and services, provided that such integration complies with the API Documentation, these Terms, and all Applicable Law. You may not use the API to build a product or service that is competitive with or substantially replicates the Services.</p>
            <h3>4.3 License Restrictions</h3>
            <p>Except as expressly permitted by these Terms or with the prior written consent of the Company, you shall not:</p>
            <ol>
              <li>copy, modify, adapt, translate, reverse engineer, decompile, disassemble, or create derivative works based on the Services or any Company IP;</li>
              <li>sell, resell, license, sublicense, distribute, rent, lease, or otherwise transfer the Services or any Output to third parties for commercial purposes without the Company's express written authorization;</li>
              <li>use the Services to build a product or service that competes with LLM Fusion, including any multi-model orchestration, AI deliberation, or AI synthesis platform;</li>
              <li>remove, alter, or obscure any copyright, trademark, or other proprietary notices from the Services;</li>
              <li>use automated tools to systematically extract Outputs in bulk for the purpose of training, fine-tuning, or benchmarking competing AI models;</li>
              <li>use the Services in any manner that could damage, disable, overburden, or impair the Company's infrastructure or interfere with other users' access;</li>
              <li>circumvent or attempt to circumvent any usage limits, rate limits, security measures, or access controls implemented by the Company.</li>
            </ol>
          </section>

          <section className="legal-section" id="s5">
            <div className="legal-sec-num">§ 05</div>
            <h2>Acceptable Use Policy</h2>
            <p>The Services may be used only for lawful purposes and in accordance with this Acceptable Use Policy. You represent and warrant that your use of the Services will comply with all Applicable Law, including but not limited to laws governing intellectual property, data privacy, export controls, anti-money laundering, and counter-terrorism financing.</p>
            <h3>5.1 Permitted Uses</h3>
            <p>You may use the Services for any legitimate business, research, creative, or personal purpose that does not violate these Terms, including: software development and code review; legal and business research (subject to Section 7.3 disclaimers); content creation and editing; data analysis and summarization; educational and academic use; and professional productivity tasks.</p>
            <h3>5.2 Baseline Content Standards</h3>
            <p>You must not submit Prompts designed to elicit, or use Outputs that contain:</p>
            <ol>
              <li>content that sexually exploits minors in any form, including child sexual abuse material (CSAM);</li>
              <li>specific, actionable instructions for creating weapons capable of mass casualties, including chemical, biological, radiological, or nuclear (CBRN) weapons;</li>
              <li>content designed to facilitate real-world violence, terrorism, or genocide;</li>
              <li>content that defames, harasses, or unlawfully discriminates against identifiable individuals or protected groups;</li>
              <li>malicious code, malware, ransomware, or exploits designed to compromise computer systems;</li>
              <li>fraudulent content, including fake identities, phishing materials, or content designed to facilitate financial fraud.</li>
            </ol>
          </section>

          <section className="legal-section" id="s6">
            <div className="legal-sec-num">§ 06</div>
            <h2>Prohibited Conduct</h2>
            <p>In addition to the content standards above, the following conduct is strictly prohibited and may result in immediate account termination and legal action:</p>
            <ol>
              <li><strong>Abuse of the Free Tier.</strong> Creating multiple accounts to access the free tier multiple times, using disposable email addresses to circumvent account limits, or engaging in any other circumvention of the one-welcome-grant-per-person limit;</li>
              <li><strong>Scraping and Bulk Extraction.</strong> Using automated scripts, bots, or tools to make API calls in excess of stated rate limits, or systematically harvesting Outputs for purposes other than your own legitimate use;</li>
              <li><strong>Competitive Intelligence Harvesting.</strong> Using the Services to systematically probe, benchmark, or extract information about the Company's Council Methodology, model selection logic, or other proprietary systems;</li>
              <li><strong>Prompt Injection Attacks.</strong> Submitting Prompts designed to override, manipulate, or circumvent the safety or operational guidelines of the underlying LLMs or the Company's orchestration layer;</li>
              <li><strong>Denial of Service.</strong> Sending a volume of API requests that constitutes, or reasonably appears intended to constitute, a distributed denial of service attack against the Company's infrastructure;</li>
              <li><strong>Unauthorized Resale.</strong> Selling, reselling, or offering the Services as your own product or API without a separate written reseller agreement with the Company;</li>
              <li><strong>False Representations.</strong> Impersonating the Company, its employees, or other users; making false statements about affiliation with the Company; or misrepresenting the nature or source of Outputs to third parties;</li>
              <li><strong>Sanctions Violations.</strong> Using the Services from a jurisdiction subject to comprehensive UAE, US, EU, or UN economic sanctions, or on behalf of, or for the benefit of, any person or entity appearing on the UAE Local Terrorist List, the US Treasury OFAC Specially Designated Nationals list, or similar sanctions lists;</li>
              <li><strong>Violation of Third-Party Rights.</strong> Submitting User Content that infringes, misappropriates, or otherwise violates the intellectual property, privacy, or other rights of any third party;</li>
              <li><strong>Regulatory Violations.</strong> Using the Services in a manner that would violate any Applicable Law, including using Outputs to make or communicate consequential decisions in regulated industries without appropriate human oversight and professional review.</li>
            </ol>
          </section>

          <section className="legal-section" id="s7">
            <div className="legal-sec-num">§ 07</div>
            <h2>AI Services, Outputs, and Limitations</h2>
            <p>This section sets forth critical limitations and disclaimers specific to the AI-powered nature of the Services. Please read this section with particular care.</p>
            <h3>7.1 Nature of AI Services</h3>
            <p>The Services utilize multiple large language models ("LLMs") operated by independent third-party Model Providers, currently including Anthropic, PBC (Claude); OpenAI, LLC (GPT series); Google LLC (Gemini); Meta Platforms, Inc. (Llama); Mistral AI SAS; and others accessible through OpenRouter, Inc.'s model aggregation platform. The Company does not operate, train, or control these underlying LLMs, and the behavior, capabilities, and limitations of each LLM are determined by its respective Model Provider. The Company makes no representations regarding any Model Provider's compliance with Applicable Law or the suitability of any LLM for any particular purpose.</p>
            <h3>7.2 No Guarantee of Output Accuracy</h3>
            <p>All Outputs are produced by probabilistic AI systems. The Company expressly disclaims any representation, warranty, or guarantee, whether express or implied, regarding the accuracy, completeness, factual correctness, logical validity, absence of bias, timeliness, or reliability of any Output. Outputs may contain, without limitation:</p>
            <ol>
              <li>factual inaccuracies, fabrications, or "hallucinations" — plausible-sounding statements that are demonstrably false;</li>
              <li>logical errors, faulty reasoning, or incorrect mathematical calculations;</li>
              <li>outdated information that does not reflect events, developments, or changes occurring after the training cutoff of the relevant LLM;</li>
              <li>political, demographic, cultural, or ideological biases inherited from training data;</li>
              <li>inconsistent, contradictory, or materially different responses to identical Prompts across sessions;</li>
              <li>outputs that, while technically responsive, are incomplete, misleading, or inappropriate for the User's specific context.</li>
            </ol>
            <div className="legal-caps-notice">THE COUNCIL MECHANISM, INCLUDING CONFIDENCE SCORES AND SYNTHESIS OUTPUTS, REPRESENTS A PROBABILISTIC ASSESSMENT BY AI SYSTEMS AND DOES NOT CONSTITUTE A GUARANTEE OF FACTUAL ACCURACY OR DECISION QUALITY. UNANIMOUS MODEL AGREEMENT WITHIN A COUNCIL DOES NOT ESTABLISH FACTUAL CORRECTNESS.</div>
            <h3>7.3 Not Professional Advice</h3>
            <p>No Output constitutes, and shall not be construed as, legal advice, financial or investment advice, medical or clinical advice, psychological or therapeutic advice, accounting or tax advice, regulatory compliance guidance, engineering or structural advice, or any other form of professional advice regulated by Applicable Law. You must not rely on any Output as a substitute for consultation with a qualified, licensed professional. The Company expressly disclaims all liability for any action taken or omitted in reliance upon any Output.</p>
            <h3>7.4 High-Risk Applications</h3>
            <div className="legal-warn-box">
              <div className="legal-warn-label">Restricted Use</div>
              <p>The Services are not designed, tested, certified, or intended for use in high-risk applications including: medical diagnosis, clinical decision support, or healthcare treatment; legal proceedings, judicial decisions, or law enforcement; financial trading, investment decisions, or regulated financial reporting; critical infrastructure or industrial control systems; nuclear, chemical, biological, or radiological applications; autonomous vehicles or aviation systems; or educational assessments with significant life consequences. You assume all risk for such use, and the Company disclaims all liability therefor.</p>
            </div>
            <h3>7.5 Council-Specific Limitations</h3>
            <p>The Company's Council Methodology is proprietary and represents the Company's current best approach to multi-model deliberation. You acknowledge that: (a) the specific models participating in any Council session may vary based on availability, pricing, and Company configuration decisions; (b) the Chairman model selection and synthesis process involve heuristics that may not capture all material nuances in underlying model responses; (c) the Company does not guarantee that the Council will always select the most accurate, safest, or most appropriate response; (d) confidence scores are statistical estimates and should not be interpreted as certainty thresholds.</p>
            <h3>7.6 Model Availability and Changes</h3>
            <p>The composition of models available through the Services may change at any time without notice, including removal of models, addition of new models, changes to model versions, and changes to Model Provider terms. The Company is not responsible for changes in LLM capability, behavior, or availability made by Model Providers, nor for any resulting change in Output quality.</p>
          </section>

          <section className="legal-section" id="s8">
            <div className="legal-sec-num">§ 08</div>
            <h2>EU Artificial Intelligence Act Compliance</h2>
            <div className="legal-info-box">
              <div className="legal-info-label">Regulatory Reference</div>
              <p>Regulation (EU) 2024/1689 of the European Parliament and of the Council on Artificial Intelligence ("EU AI Act" or "AI Act") imposes obligations on providers and deployers of AI systems within or affecting the European Union. The following provisions address the Company's compliance obligations and clarify User responsibilities.</p>
            </div>
            <h3>8.1 Classification of the Services</h3>
            <p>The Services are built upon general-purpose AI models ("GPAI models") as defined in Article 3(63) of the AI Act. The Company operates as a deployer of such GPAI models within the meaning of the AI Act and complies with all applicable obligations arising from that classification, including transparency requirements under Article 52 and applicable provisions of the GPAI Code of Practice.</p>
            <h3>8.2 High-Risk AI System Restrictions</h3>
            <p>The Services are not designed, tested, or certified for integration into high-risk AI systems as defined under Annex III of the AI Act, which includes AI systems used in: (a) biometric identification and categorization; (b) critical infrastructure; (c) education and vocational training; (d) employment and workers management; (e) essential private and public services; (f) law enforcement; (g) migration, asylum, and border control; (h) administration of justice. You are solely responsible for determining whether your use of the Services, as integrated into your own products, constitutes or contributes to a high-risk AI system and for ensuring compliance with all applicable AI Act obligations, including conformity assessments, technical documentation, human oversight, and registration requirements.</p>
            <h3>8.3 Transparency Obligations</h3>
            <p>In compliance with Article 52 of the AI Act, the Company discloses that the Services use AI-generated content. Where you deploy Outputs in interfaces that interact with natural persons, you are independently responsible for ensuring that such persons are informed they are interacting with AI-generated content, unless such disclosure is already apparent from the context.</p>
            <h3>8.4 Prohibited AI Practices</h3>
            <p>In compliance with Article 5 of the AI Act, you must not use the Services in any manner that would constitute a prohibited AI practice, including subliminal manipulation of behavior, exploitation of vulnerable groups, real-time remote biometric identification in public spaces, or social scoring. The Company reserves the right to terminate accounts used for prohibited AI practices immediately upon discovery.</p>
            <h3>8.5 Fundamental Rights Impact</h3>
            <p>You are responsible for conducting any required fundamental rights impact assessments and ensuring that your use of the Services does not disproportionately impact the rights of individuals protected under the EU Charter of Fundamental Rights and applicable national law.</p>
          </section>

          <section className="legal-section" id="s9">
            <div className="legal-sec-num">§ 09</div>
            <h2>API Access, Rate Limits, and Fair Use</h2>
            <h3>9.1 Rate Limits</h3>
            <p>The Services are subject to rate limits that apply across all accounts. Current rate limits are documented in the API Documentation and may be adjusted from time to time. You must design your integrations to respect and gracefully handle rate limit responses. The Company may implement additional rate controls without notice to protect the integrity and availability of the Services for all users.</p>
            <h3>9.2 Fair Use</h3>
            <p>API usage is subject to a fair use policy. Usage patterns that the Company reasonably determines to be abusive, unusually high, or inconsistent with legitimate business use may result in throttling, suspension, or termination of your account. The Company will make commercially reasonable efforts to contact you before taking such action, except in cases of clear abuse, security incidents, or violations of Applicable Law.</p>
            <h3>9.3 Service Availability</h3>
            <p>The Company targets a service availability of 99.5% monthly uptime, measured against the Company's API endpoints. Downtime attributable to maintenance windows, Force Majeure events, third-party infrastructure failures (including Model Provider outages or OpenRouter unavailability), or events outside the Company's reasonable control shall not be counted against this target. The Company does not warrant any specific uptime level for accounts using only the welcome credit grant.</p>
            <h3>9.4 Streaming</h3>
            <p>Where streaming output is supported, the Company makes commercially reasonable efforts to maintain stream continuity but does not guarantee uninterrupted streaming. The Company shall not be liable for costs incurred from incomplete streaming requests.</p>
            <h3>9.5 Versioning</h3>
            <p>The Company may release new API versions and may deprecate older versions with a minimum notice period of ninety (90) days for customers. Continued use of a deprecated API version after the end-of-life date is at your own risk.</p>
          </section>

          <section className="legal-section" id="s10">
            <div className="legal-sec-num">§ 10</div>
            <h2>Intellectual Property Rights</h2>
            <h3>10.1 Company Intellectual Property</h3>
            <p>The Company retains all right, title, and interest in and to: (a) the Services and all underlying software, algorithms, and architecture; (b) the Council Methodology and all related trade secrets, methods, and processes; (c) the Company's brand, trademarks, logos, and visual identity; (d) all Documentation, training materials, and marketing content; (e) all aggregated, anonymized, and de-identified data and analytics derived from platform operations; (f) all improvements, enhancements, or derivatives of the foregoing. Nothing in these Terms constitutes a transfer of any ownership interest in Company IP.</p>
            <h3>10.2 Output Ownership</h3>
            <p>Subject to your compliance with these Terms and payment of applicable fees, and to the extent permitted by Applicable Law, you own the Outputs generated in response to your Prompts. The Company does not claim ownership of Outputs. You acknowledge that: (a) the Company cannot guarantee that Outputs are free from third-party intellectual property claims; (b) similar Outputs may be generated for other users who submit similar Prompts; (c) it is your sole responsibility to review Outputs for IP issues before commercial use; (d) the Company bears no liability for IP infringement claims arising from your use of Outputs.</p>
            <h3>10.3 Feedback Assignment</h3>
            <p>You irrevocably assign to the Company all right, title, and interest in any Feedback (suggestions, ideas, evaluations, or recommendations regarding the Services) that you provide, and the Company may use such Feedback without restriction, attribution, or compensation.</p>
            <h3>10.4 Copyright Infringement Notices</h3>
            <p>The Company respects intellectual property rights. To submit a copyright infringement notice, contact the Company's legal team at <strong>chief@llmfusion.app</strong> with: (a) identification of the copyrighted work; (b) identification of the allegedly infringing material and its location; (c) your contact information; (d) a statement of good faith belief that the use is unauthorized; and (e) a statement, under penalty of perjury, that the information is accurate and you are authorized to act on behalf of the copyright owner.</p>
          </section>

          <section className="legal-section" id="s11">
            <div className="legal-sec-num">§ 11</div>
            <h2>User Content</h2>
            <h3>11.1 Your Ownership</h3>
            <p>You retain ownership of all User Content you submit to the Services. The Company does not claim any ownership interest in your User Content.</p>
            <h3>11.2 License Grant to the Company</h3>
            <p>By submitting User Content, you grant the Company a limited, non-exclusive, worldwide, royalty-free license to: (a) process, transmit, and route User Content to Model Providers as necessary to provide the Services; (b) temporarily store User Content as required by the technical operation of the Services and as described in the Privacy Policy; (c) use aggregated, anonymized, and de-identified derivatives of User Content to improve, train, and optimize the Services and the Council Methodology, provided such use does not identify you or your organization.</p>
            <h3>11.3 Your Representations Regarding User Content</h3>
            <p>You represent and warrant that: (a) you own or have all necessary rights to submit your User Content; (b) your User Content does not violate these Terms or Applicable Law; (c) your User Content does not infringe the intellectual property, privacy, or other rights of third parties; (d) submitting or processing your User Content will not violate any confidentiality obligations you owe to third parties; and (e) if your User Content includes personal data of third parties, you have obtained all necessary consents and legal bases for processing such data through the Services.</p>
            <h3>11.4 Sensitive and Regulated Data</h3>
            <p>You must not submit Prompts containing: (a) protected health information (PHI) as defined under the US Health Insurance Portability and Accountability Act (HIPAA), unless you have entered into a separate Business Associate Agreement with the Company; (b) cardholder data subject to PCI DSS, including payment card numbers, CVVs, or authentication data; (c) government-issued identification numbers (Emirates ID, Social Security Numbers, passport numbers, etc.); (d) classified or export-controlled information; or (e) personal data of EU/EEA data subjects if the Prompt would result in a violation of the GDPR. The Company shall have no liability for consequences arising from your submission of such data in violation of this section.</p>
          </section>

          <section className="legal-section" id="s12">
            <div className="legal-sec-num">§ 12</div>
            <h2>Fees, Billing, and Payment Terms</h2>
            <h3>12.1 Pricing</h3>
            <p>Current pricing is set forth on the Company's pricing page and is incorporated herein by reference. The Services are offered on a pure pay-as-you-go basis: there are no subscriptions and no monthly fees. You prepay Credits at US$1.00 per 100 Credits (one Credit equals one United States cent of usage), with a minimum top-up of US$5.00, and consume them as you use the Services. Credits are billed at the same published rate for all Users. Credits never expire, as set forth in Section 13.3. The Company reserves the right to modify pricing upon thirty (30) days' written notice to Users.</p>
            <h3>12.2 Payment Methods</h3>
            <p>The Company accepts payment by major credit cards, debit cards, and other payment methods as listed in the billing portal. By providing payment information, you authorize the Company to charge the applicable fees to your payment method. You represent that you are authorized to use the payment method provided.</p>
            <h3>12.3 Taxes</h3>
            <p>All fees are exclusive of applicable taxes, duties, or government levies, including UAE Value Added Tax (VAT), GST, and sales tax. You are responsible for paying all applicable taxes associated with your use of the Services, except for taxes on the Company's net income. The Company may collect and remit taxes as required by Applicable Law.</p>
            <h3>12.4 Overdue Payments</h3>
            <p>Because Credits are prepaid, fees are collected at the time you purchase Credits. Any invoiced amounts that become overdue accrue interest at the lesser of 1.5% per month or the maximum rate permitted by Applicable Law. The Company may suspend your account for non-payment after written notice and a seven (7) day cure period, except in cases of suspected fraud.</p>
            <h3>12.5 Price Changes</h3>
            <p>The Company reserves the right to change its pricing at any time. Price changes apply to Credit purchases made after the change takes effect and do not affect Credits you have already purchased. Your continued use of the Services after a price change constitutes acceptance of the new pricing.</p>
          </section>

          <section className="legal-section" id="s13">
            <div className="legal-sec-num">§ 13</div>
            <h2>Refunds and Credits</h2>
            <h3>13.1 Credits Are Non-Refundable</h3>
            <p>All Credits — whether purchased or issued as promotional or service credits — are non-refundable, have no cash or monetary value, and are not transferable or redeemable for cash. Because the Company incurs underlying model costs from Model Providers at the time of each Council session, the Company cannot issue refunds for consumed Credits or for unconsumed Credit balances, regardless of whether the Output met your expectations or was ultimately unused by your end users.</p>
            <h3>13.2 Service Disruptions</h3>
            <p>In the event of a service disruption attributable solely to the Company (excluding Model Provider outages), the Company may, at its sole discretion, issue Credits equivalent to the disruption period for affected Users. Such Credits are the User's sole remedy for service disruptions.</p>
            <h3>13.3 Credit Validity; No Expiration</h3>
            <p>Credits do not expire. Purchased Credits remain available to your account indefinitely while your account remains open and in good standing — there is no monthly reset and no expiry date. Credits are forfeited only upon (a) termination of your account by the Company for breach of these Terms, or (b) closure of your account at your request, and in each case are not redeemable for cash or refund. The Company may specify a different validity period for specific promotional or service credits at the time of issuance.</p>
            <h3>13.4 Consumer Rights</h3>
            <p>Nothing in this Section 13 limits any statutory rights you may have under Applicable Law, including consumer protection laws applicable in your jurisdiction.</p>
          </section>

          <section className="legal-section" id="s14">
            <div className="legal-sec-num">§ 14</div>
            <h2>Free Tier and Trial Access</h2>
            <h3>14.1 Free Tier</h3>
            <p>The Company provides a Pay-As-You-Go entry option that includes a one-time welcome grant of 500 Credits to permit evaluation of the Services. Free tier access is provided "as-is" and without any service level commitments, uptime guarantees, or priority support.</p>
            <h3>14.2 One Per Entity</h3>
            <p>The welcome Credit grant is available once per legal entity and once per individual person. Creating multiple accounts to obtain multiple welcome grants constitutes fraud and may result in termination of all associated accounts and pursuit of applicable legal remedies.</p>
            <h3>14.3 No Warranties for Free Tier</h3>
            <p>THE FREE TIER AND ANY TRIAL ACCESS IS PROVIDED WITHOUT WARRANTY OF ANY KIND. THE COMPANY EXPRESSLY DISCLAIMS ALL WARRANTIES AND CONDITIONS, INCLUDING WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, TITLE, AND NON-INFRINGEMENT WITH RESPECT TO THE FREE TIER. THE COMPANY RESERVES THE RIGHT TO MODIFY, RESTRICT, OR DISCONTINUE THE FREE TIER AT ANY TIME WITHOUT NOTICE.</p>
            <h3>14.4 Trial Terms</h3>
            <p>Any promotional trial access granted by the Company is subject to these Terms, any additional conditions communicated at the time of the trial offer, and terminates automatically at the end of the stated trial period. The Company may terminate trial access at any time if it determines that you are not using the Services in good faith for evaluation purposes.</p>
          </section>

          <section className="legal-section" id="s15">
            <div className="legal-sec-num">§ 15</div>
            <h2>Third-Party Services and Integrations</h2>
            <h3>15.1 Model Providers</h3>
            <p>The Services incorporate LLMs provided by third-party Model Providers accessed through OpenRouter, Inc. and direct provider agreements. Your Prompts and User Content are transmitted to these Model Providers as necessary to generate Outputs. Each Model Provider operates under its own terms of service, acceptable use policies, and privacy practices. By using the Services, you acknowledge and agree to the transmission of your User Content to these Model Providers. The Company is not responsible for the practices, actions, or failures of any Model Provider.</p>
            <h3>15.2 OpenRouter</h3>
            <p>The Company uses OpenRouter, Inc. ("OpenRouter") as a model aggregation layer to access certain third-party LLMs. OpenRouter's terms of service and privacy policy govern OpenRouter's processing of data transmitted through its platform. The Company is not responsible for OpenRouter's availability, pricing changes, or modifications to its model catalog.</p>
            <h3>15.3 Third-Party Links and Integrations</h3>
            <p>The Services may contain links to, or integration capabilities with, third-party websites, services, or tools. The Company does not endorse, control, or assume any responsibility for the content, privacy practices, or terms of such third-party services. Your use of third-party services is governed by those services' own terms and policies.</p>
            <h3>15.4 No Endorsement</h3>
            <p>References to third-party products, services, or companies in the Services or Documentation do not constitute an endorsement or recommendation by the Company.</p>
          </section>

          <section className="legal-section" id="s16">
            <div className="legal-sec-num">§ 16</div>
            <h2>Confidentiality</h2>
            <h3>16.1 Mutual Confidentiality</h3>
            <p>Each party may have access to information of the other party that is designated as confidential or that should reasonably be understood to be confidential given the nature of the information and the circumstances of disclosure ("Confidential Information"). Neither party shall disclose Confidential Information to any third party without the other party's prior written consent, except as expressly permitted herein.</p>
            <h3>16.2 Company Confidential Information</h3>
            <p>Company Confidential Information includes, without limitation: the Council Methodology, API architecture, pricing algorithms, model performance data, roadmaps, financial information, and all other non-public business information. You shall use Company Confidential Information only as necessary to use the Services in accordance with these Terms.</p>
            <h3>16.3 User Confidential Information</h3>
            <p>The Company shall protect the confidentiality of User Content transmitted through the Services in accordance with the Privacy Policy. The Company shall not disclose User Content to third parties except as necessary to provide the Services, as required by Applicable Law, or as set forth in the Privacy Policy.</p>
            <h3>16.4 Exceptions</h3>
            <p>Confidentiality obligations do not apply to information that: (a) is or becomes publicly known through no breach of this Agreement; (b) was already known to the receiving party without restriction prior to disclosure; (c) is independently developed by the receiving party without use of the Confidential Information; or (d) is required to be disclosed by law, court order, or regulatory requirement, provided the receiving party gives prompt notice where permitted and cooperates with the disclosing party's efforts to seek a protective order.</p>
          </section>

          <section className="legal-section" id="s17">
            <div className="legal-sec-num">§ 17</div>
            <h2>Disclaimer of Warranties</h2>
            <div className="legal-caps-notice">TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE LAW, THE SERVICES, INCLUDING ALL OUTPUTS, ARE PROVIDED "AS IS" AND "AS AVAILABLE," WITHOUT WARRANTY OF ANY KIND, EXPRESS, IMPLIED, OR STATUTORY. THE COMPANY EXPRESSLY DISCLAIMS ALL WARRANTIES, INCLUDING BUT NOT LIMITED TO: (A) ANY IMPLIED WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, TITLE, OR NON-INFRINGEMENT; (B) ANY WARRANTY THAT THE SERVICES WILL BE UNINTERRUPTED, ERROR-FREE, TIMELY, SECURE, OR FREE FROM VIRUSES OR OTHER HARMFUL COMPONENTS; (C) ANY WARRANTY REGARDING THE ACCURACY, COMPLETENESS, RELIABILITY, OR SUITABILITY OF ANY OUTPUT; (D) ANY WARRANTY THAT THE SERVICES WILL MEET YOUR REQUIREMENTS; (E) ANY WARRANTY ARISING FROM COURSE OF DEALING, USAGE, OR TRADE PRACTICE. NO ADVICE OR INFORMATION, WHETHER ORAL OR WRITTEN, OBTAINED FROM THE COMPANY OR THROUGH THE SERVICES CREATES ANY WARRANTY NOT EXPRESSLY STATED IN THESE TERMS.</div>
            <p>Some jurisdictions do not allow the exclusion of certain warranties. To the extent such exclusions are prohibited, the Company's warranties are limited to the minimum scope and duration required by Applicable Law.</p>
          </section>

          <section className="legal-section" id="s18">
            <div className="legal-sec-num">§ 18</div>
            <h2>Limitation of Liability</h2>
            <div className="legal-caps-notice">TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE LAW: (A) IN NO EVENT SHALL THE COMPANY, ITS OFFICERS, DIRECTORS, EMPLOYEES, AGENTS, LICENSORS, OR SERVICE PROVIDERS BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL, PUNITIVE, OR EXEMPLARY DAMAGES, INCLUDING BUT NOT LIMITED TO LOSS OF REVENUE, LOSS OF PROFITS, LOSS OF BUSINESS OPPORTUNITY, LOSS OF DATA, LOSS OF GOODWILL, BUSINESS INTERRUPTION, OR COST OF SUBSTITUTE SERVICES, EVEN IF THE COMPANY HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH DAMAGES AND EVEN IF A REMEDY FAILS OF ITS ESSENTIAL PURPOSE; (B) THE COMPANY'S AGGREGATE LIABILITY ARISING OUT OF OR RELATED TO THESE TERMS OR YOUR USE OF THE SERVICES SHALL NOT EXCEED THE GREATER OF: (i) THE TOTAL FEES ACTUALLY PAID BY YOU TO THE COMPANY IN THE THREE (3) CALENDAR MONTHS IMMEDIATELY PRECEDING THE EVENT GIVING RISE TO THE CLAIM, OR (ii) ONE HUNDRED UNITED STATES DOLLARS ($100.00).</div>
            <p>This limitation applies regardless of the form of action, whether based in contract, tort (including negligence), strict liability, statute, or any other legal or equitable theory, and regardless of whether the Company has been informed of the possibility of such damage.</p>
            <p>You acknowledge that the fees paid under these Terms reflect the allocation of risk set forth herein and that the Company would not provide the Services at such fees without these limitations.</p>
            <p>Some jurisdictions do not allow limitations on liability. To the extent such limitations are prohibited by Applicable Law, the Company's liability is limited to the minimum scope permitted by such law.</p>
          </section>

          <section className="legal-section" id="s19">
            <div className="legal-sec-num">§ 19</div>
            <h2>Indemnification</h2>
            <h3>19.1 Indemnification by User</h3>
            <p>You shall defend, indemnify, and hold harmless the Company and its officers, directors, employees, agents, affiliates, licensors, and service providers from and against any and all claims, damages, losses, liabilities, costs, and expenses (including reasonable attorneys' fees and court costs) arising out of or relating to: (a) your use of the Services in violation of these Terms or Applicable Law; (b) your User Content, including any claim that your User Content infringes or misappropriates the intellectual property or other rights of any third party; (c) your breach of any representation, warranty, or obligation in these Terms; (d) your deployment of Outputs in products or services without adequate human review or oversight; (e) any third-party claim arising from your use of Outputs as professional advice; (f) your use of the Services in any high-risk application; or (g) your violation of any Model Provider's acceptable use policy through use of the Services.</p>
            <h3>19.2 Indemnification Procedure</h3>
            <p>The Company shall: (a) promptly notify you of any claim for which indemnification may be sought; (b) allow you to assume control of the defense of such claim; and (c) provide reasonable cooperation in the defense of such claim at your expense. The Company reserves the right to participate in the defense of any claim with counsel of its choosing, at its own expense. You may not settle any claim in a manner that imposes any obligation, liability, or admission on the Company without the Company's prior written consent.</p>
          </section>

          <section className="legal-section" id="s20">
            <div className="legal-sec-num">§ 20</div>
            <h2>Termination and Suspension</h2>
            <h3>20.1 Termination by You</h3>
            <p>You may terminate these Terms at any time by cancelling your account through the account dashboard. Termination does not relieve you of any obligation to pay fees that have accrued prior to the termination date.</p>
            <h3>20.2 Termination or Suspension by Company</h3>
            <p>The Company may suspend or terminate your access to the Services immediately, with or without notice, if: (a) you breach any provision of these Terms; (b) you fail to pay any fees when due after the applicable cure period; (c) you engage in conduct that the Company reasonably determines poses a risk to the Company, its infrastructure, or other users; (d) the Company is required to do so by Applicable Law or a government authority; (e) your account remains inactive for more than twelve (12) consecutive months; or (f) the Company discontinues the Services generally or in the relevant region.</p>
            <h3>20.3 Effect of Termination</h3>
            <p>Upon termination: (a) all licenses granted to you under these Terms immediately cease; (b) you must immediately cease all use of the Services and API; (c) any outstanding payment obligations survive termination; (d) the Company may delete your account data in accordance with the Privacy Policy; (e) provisions of these Terms that by their nature should survive, including Sections 7, 10, 16, 17, 18, 19, 21, and 22, shall survive termination indefinitely.</p>
            <h3>20.4 No Liability for Termination</h3>
            <p>The Company shall not be liable to you or any third party for any termination of your access to the Services in accordance with these Terms. You are responsible for maintaining backups of any data or Outputs that you wish to retain prior to termination.</p>
          </section>

          <section className="legal-section" id="s21">
            <div className="legal-sec-num">§ 21</div>
            <h2>Governing Law and Jurisdiction</h2>
            <p>These Terms shall be governed by and construed in accordance with the federal laws of the United Arab Emirates and the laws of the Emirate of Dubai applicable therein, without regard to its conflict of law provisions. The United Nations Convention on Contracts for the International Sale of Goods (CISG) is expressly excluded from these Terms.</p>
            <p>For any dispute not subject to mandatory arbitration under Section 22, you consent to the exclusive jurisdiction and venue of the courts of the Emirate of Dubai, United Arab Emirates. You waive any objection to venue in such courts and waive any claim that such courts are an inconvenient forum.</p>
            <p>If you are a consumer in a jurisdiction whose laws mandate local court jurisdiction or grant non-waivable rights, those laws shall apply to the extent required, but these Terms shall otherwise govern your relationship with the Company.</p>
          </section>

          <section className="legal-section" id="s22">
            <div className="legal-sec-num">§ 22</div>
            <h2>Dispute Resolution and Mandatory Arbitration</h2>
            <div className="legal-caps-notice">PLEASE READ THIS SECTION CAREFULLY. IT REQUIRES YOU TO ARBITRATE MOST DISPUTES WITH THE COMPANY AND LIMITS HOW YOU CAN SEEK RELIEF.</div>
            <h3>22.1 Agreement to Arbitrate</h3>
            <p>Except as provided in Section 22.4, any dispute, controversy, or claim arising out of or relating to these Terms, the Services, or any Output, whether based in contract, tort, statute, fraud, misrepresentation, or any other legal theory ("Dispute"), shall be exclusively resolved by final and binding arbitration administered by the Dubai International Arbitration Centre ("DIAC") under its Arbitration Rules in force at the time the arbitration is commenced, rather than by a court of law.</p>
            <h3>22.2 Arbitration Procedure</h3>
            <p>The arbitration shall be: (a) conducted by a single arbitrator selected in accordance with the applicable DIAC Rules; (b) seated in Dubai, United Arab Emirates, with hearings conducted by video conference at the Company's election for claims below USD 25,000; (c) conducted in the English language; (d) governed by the substantive law set forth in Section 21; (e) confidential, with neither party disclosing the existence, content, or results of the arbitration without the other party's prior written consent, except as required by Applicable Law.</p>
            <h3>22.3 Costs</h3>
            <p>Each party shall bear its own attorneys' fees and costs. DIAC administrative fees and arbitrator compensation shall be allocated in accordance with the applicable DIAC Rules, except that the Company shall pay such fees for consumer claims where required by Applicable Law.</p>
            <h3>22.4 Excluded Claims</h3>
            <p>Notwithstanding the foregoing, either party may seek emergency injunctive relief in the courts of Dubai to protect intellectual property rights or Confidential Information pending arbitration. Small claims actions within applicable jurisdictional limits are also excluded from arbitration.</p>
            <h3>22.5 Opt-Out</h3>
            <p>You may opt out of this arbitration provision by notifying the Company in writing at <strong>chief@llmfusion.app</strong> within thirty (30) days of first accepting these Terms. Your opt-out notice must include your name, account email address, and a clear statement that you are opting out of the arbitration provision. Opting out does not affect any other term of this Agreement.</p>
          </section>

          <section className="legal-section" id="s23">
            <div className="legal-sec-num">§ 23</div>
            <h2>Class Action Waiver and Jury Trial Waiver</h2>
            <div className="legal-caps-notice">CLASS ACTION WAIVER: TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE LAW, ALL DISPUTES SHALL BE RESOLVED ON AN INDIVIDUAL BASIS. YOU WAIVE YOUR RIGHT TO PARTICIPATE IN A CLASS ACTION, COLLECTIVE ACTION, CONSOLIDATED ACTION, OR REPRESENTATIVE ACTION AGAINST THE COMPANY. THE ARBITRATOR SHALL HAVE NO AUTHORITY TO CONSOLIDATE CLAIMS OF MULTIPLE PERSONS OR ENTITIES, OR TO PRESIDE OVER A CLASS OR REPRESENTATIVE PROCEEDING. IF A COURT DETERMINES THAT THIS CLASS ACTION WAIVER IS UNENFORCEABLE WITH RESPECT TO A PARTICULAR CLAIM, THAT CLAIM SHALL BE SEVERED AND PROCEED IN COURT, WITH THE REMAINING CLAIMS PROCEEDING IN ARBITRATION.</div>
            <div className="legal-caps-notice" style={{ marginTop: 16 }}>JURY TRIAL WAIVER: TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE LAW, EACH PARTY IRREVOCABLY AND UNCONDITIONALLY WAIVES ANY RIGHT TO A JURY TRIAL IN ANY ACTION, PROCEEDING, CLAIM, OR COUNTERCLAIM ARISING OUT OF OR RELATING TO THESE TERMS OR THE SERVICES.</div>
          </section>

          <section className="legal-section" id="s24">
            <div className="legal-sec-num">§ 24</div>
            <h2>Modifications to Terms</h2>
            <h3>24.1 Right to Modify</h3>
            <p>The Company reserves the right to modify these Terms at any time. For material changes, the Company will provide at least thirty (30) days' notice to current Users by email or prominent notice within the Services. For non-material changes, the Company may update these Terms without prior notice.</p>
            <h3>24.2 Continued Use as Acceptance</h3>
            <p>Your continued use of the Services after the effective date of a modification constitutes your acceptance of the modified Terms. If you do not agree to the modified Terms, you must cease using the Services and cancel your account before the effective date of the modification.</p>
            <h3>24.3 Archived Versions</h3>
            <p>The Company will maintain a version history of these Terms, accessible through a link on the Terms page. You may request a copy of any prior version of these Terms by contacting <strong>chief@llmfusion.app</strong>.</p>
          </section>

          <section className="legal-section" id="s25">
            <div className="legal-sec-num">§ 25</div>
            <h2>General Provisions</h2>
            <h3>25.1 Entire Agreement</h3>
            <p>These Terms, together with the Privacy Policy and any applicable order forms or purchase confirmations, constitute the entire agreement between you and the Company regarding the Services and supersede all prior or contemporaneous negotiations, representations, warranties, and agreements, whether oral or written, relating to the subject matter hereof.</p>
            <h3>25.2 Severability</h3>
            <p>If any provision of these Terms is held to be invalid, illegal, or unenforceable by a court or arbitrator of competent jurisdiction, such provision shall be modified to the minimum extent necessary to make it enforceable, or if modification is not possible, severed from these Terms, and the remaining provisions shall remain in full force and effect.</p>
            <h3>25.3 Waiver</h3>
            <p>The Company's failure to enforce any right or provision of these Terms shall not constitute a waiver of that right or provision. A waiver is effective only if made in writing and signed by an authorized representative of the Company.</p>
            <h3>25.4 Assignment</h3>
            <p>You may not assign, delegate, or transfer these Terms or any of your rights or obligations hereunder, by operation of law or otherwise, without the Company's prior written consent. The Company may freely assign these Terms, including in connection with a merger, acquisition, corporate reorganization, or sale of all or substantially all of its assets, without your consent. Any attempted assignment in violation of this provision is void.</p>
            <h3>25.5 Force Majeure</h3>
            <p>Neither party shall be liable for any delay or failure to perform its obligations under these Terms to the extent caused by circumstances beyond its reasonable control, including acts of God, natural disasters, war, terrorism, civil unrest, cyberattacks originating from state-sponsored actors, failures of third-party infrastructure providers, or government actions ("Force Majeure Events"), provided the affected party gives prompt written notice and uses commercially reasonable efforts to resume performance.</p>
            <h3>25.6 Notices</h3>
            <p>Legal notices to the Company must be delivered in writing by email to <strong>chief@llmfusion.app</strong>, with a copy by courier to the Company's registered address. Notices to you shall be sent to the email address associated with your account. Notices are effective upon confirmed delivery.</p>
            <h3>25.7 Export Controls and Sanctions</h3>
            <p>The Services may be subject to UAE, US, EU, and UN export controls and economic sanctions laws and regulations. You may not access or use the Services if you are located in, a national of, or acting on behalf of a government of a country subject to comprehensive sanctions or an embargoed jurisdiction, or if you are a restricted party under applicable export control laws.</p>
            <h3>25.8 Anti-Corruption</h3>
            <p>Each party represents that it has not and will not offer, pay, promise, or authorize any payment or benefit to any government official or other person for the purpose of influencing any official act or decision in violation of any anti-corruption or anti-bribery law applicable to either party.</p>
          </section>

          <section className="legal-section" id="s26">
            <div className="legal-sec-num">§ 26</div>
            <h2>Contact Information</h2>
            <p>Questions, concerns, or legal notices regarding these Terms may be directed to:</p>
            <div className="legal-info-box" style={{ marginTop: 16 }}>
              <div className="legal-info-label">Legal Contact</div>
              <p>
                <strong>INS Sales and Solutions FZE LLC</strong><br />
                Legal Department<br />
                Email: <strong>chief@llmfusion.app</strong><br />
                Address: <strong>Al Nahda 2, Dubai, UAE</strong><br />
                Data Protection Officer: <strong>chief@llmfusion.app</strong>
              </p>
            </div>
            <p style={{ marginTop: 20 }}>For support inquiries (non-legal), please contact <strong>support@llmfusion.app</strong>.</p>
            <p>This document was last reviewed and updated by the Company's legal team on <strong>July 8, 2026</strong>. Users are advised to review this Agreement periodically for updates.</p>
          </section>
        </main>
      </div>
    </MarketingChrome>
  );
}

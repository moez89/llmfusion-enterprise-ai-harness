import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/use-cases';
const title = 'LLM Fusion Use Cases — Legal, Financial, Medical, Technical Decisions | LLM Fusion';
const description = 'When being wrong costs more than asking twice. Real multi-model AI deliberation use cases for contracts, investments, patient information, and system design.';
const ogTitle = 'For the questions where being wrong costs more than asking twice.';

const FAQ = [
  { q: 'Which use case fits a 4-model council best?', a: 'Any decision where a single hallucination would be costly to undo: contracts, investments, patient-facing content, irreversible system-design choices.' },
  { q: 'Can I use Counsel for everyday queries too?', a: 'Yes, but it\'s overkill. The honest framing: route easy queries to a single model, send high-stakes ones through the council.' },
  { q: 'Does Counsel work for code review?',         a: 'Yes — the Code Review preset combines models with complementary strengths across paradigms. Catches bugs one model would miss.' },
];

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('Use Cases')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">USE CASES</p>
  <h1>For the questions where being wrong costs more than asking twice.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">Legal analysis. Financial guidance. Medical information. Technical architecture. When the decision matters, counsel it.</p>
  <p>
    <a href="/signup?ref=usecases-hero" style="display:inline-block;background:#d97757;color:#141413;padding:14px 28px;border-radius:4px;text-decoration:none;font-weight:600;">Get API Key</a>
  </p>

  <h2>Legal — contract review where the fine print matters</h2>
  <p>A SaaS company reviews a vendor agreement for liability exposure. A single model misses a force majeure clause buried in an addendum. The council catches it because three of four models flag the inconsistency against standard terms in the same industry. <em>The 22% disagreement contained the most valuable insight.</em></p>

  <h2>Financial — investment analysis where nuance drives returns</h2>
  <p>A research team analyses a mid-cap industrial for a long position. Single-model recommendation: buy. Council recommendation: buy on a 12-month horizon with one dissent on inventory-build risk that the synthesis converts into an entry-price ceiling. Same direction, materially different position sizing.</p>

  <h2>Medical — patient-facing content where accuracy saves lives</h2>
  <p>A health platform generates drug-interaction explainers. A single model produces clean prose but misses a contraindication for patients on a specific anticoagulant. The council catches it: two members independently flag the interaction; the chairman incorporates it as a prominent caveat at the top of the explainer.</p>

  <h2>Technical — system design where the wrong choice compounds</h2>
  <p>An engineering team evaluates microservices vs. modular monolith for a 30-person startup. Single-model recommendation: microservices. Council recommendation: modular monolith with two named extraction triggers (team-size threshold, deploy contention). The synthesis turns a binary recommendation into a decision rule.</p>

  <h2>When to use Counsel</h2>
  <p><strong>Use a single model</strong> — for simple queries, chat, translation, summarisation. Fast and cheap. One perspective is enough.</p>
  <p><strong>Use a router</strong> — for high-volume workloads where cost matters more than depth. Let a classifier pick the right model.</p>
  <p><strong>Use Counsel</strong> — for decisions that compound. Where a hallucination would be costly. Where the disagreement between models is the signal you need.</p>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Use Cases', SITE_URL, path),
  faqJsonLd(FAQ),
];
export default meta;

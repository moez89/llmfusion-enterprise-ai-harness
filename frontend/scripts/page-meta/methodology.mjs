import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/methodology';
const title = 'Trust & Methodology — How Multi-Model AI Deliberation Works | LLM Fusion';
const description = 'Research-backed, Karpathy-inspired. Anonymous peer review, ensemble reasoning, designated chairman synthesis. The mechanism behind every council answer.';
const ogTitle = 'A council works because it\'s honest.';

const FAQ = [
  { q: 'Where can I read the research?',                a: 'The MIT "Improving Factuality and Reasoning in Language Models through Multiagent Debate" paper (2024) is the most cited. We also reference Artificial Analysis\'s 2026 divergence study and the LLM Consensus 100-question expert benchmark.' },
  { q: 'Is the chairman ever also a council member?',   a: 'No. The chairman and the council are different model instances by design — that separation is enforced in code and is the structural reason synthesis doesn\'t collapse back into one model\'s view.' },
  { q: 'How does anonymity work in peer review?',       a: 'During Stage 2, each model evaluates responses labelled A, B, C, D — without knowing which model produced which. The mapping is held server-side and only de-anonymised for the final reasoning trace shown to the user.' },
  { q: 'Is multi-model AI just averaging?',             a: 'No. Averaging would flatten disagreement. The chairman is asked to integrate the highest-ranked points, name conflicts, and present caveats — the goal is a defensible synthesis, not a mean.' },
];

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('Trust & Methodology')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">TRUST &amp; METHODOLOGY</p>
  <h1>A council doesn't work because it's bigger. It works because it's honest.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">The research, the mechanism, and the principles behind multi-model deliberation.</p>

  <h2>The research</h2>
  <p>In statistical learning, ensembles consistently outperform individual models. The same principle applies to language models: aggregating diverse perspectives reduces the variance of any single predictor and surfaces blind spots that any one model would otherwise miss.</p>
  <p>A 2024 study by MIT researchers (<em>Improving Factuality and Reasoning in Language Models through Multiagent Debate</em>) found that models produce more accurate results when they critique each other's responses across arithmetic, factuality, and reasoning benchmarks.</p>
  <p>Independent testing across 100 expert-level questions in finance, law, medicine, and technology has shown multi-model synthesis matching or outperforming the best individual frontier model — without performance degradation on the questions where a single model was already correct.</p>
  <blockquote>This isn't a theory. It's a documented, replicated finding across multiple research groups. See our <a href="/benchmarks">live benchmark page</a> for current frontier-model scores and how a council composite compares.</blockquote>

  <h2>The mechanism — how anonymous peer review prevents groupthink</h2>
  <h3>1. Models respond independently</h3>
  <p>No model sees the others' work during Stage 1. This prevents anchoring bias — the well-documented effect where the first answer in a sequence pulls subsequent answers toward it.</p>
  <h3>2. Reviews are anonymous</h3>
  <p>During Stage 2, each model evaluates responses labelled A, B, C, D — without knowing which model produced which. This prevents reputation effects and removes any bias toward "what the famous model would say."</p>
  <h3>3. The chairman is designated, not dominant</h3>
  <p>The synthesis model's job is integration, not opinion. It weighs the peer reviews, not its own preferences. The chairman is never also a council member — that separation is enforced in code.</p>

  <h2>From a weekend project to a production platform</h2>
  <p>LLM Fusion was inspired by Andrej Karpathy's open-source LLM Council — a lightweight interface he built in a single weekend to query multiple models and have them review each other's work. The concept was simple: important questions deserve more than one opinion.</p>
  <p>We took that idea and built the production infrastructure around it — streaming, caching, presets, confidence scoring, OpenAI-compatible auth, an MCP server, and an API that drops into any existing workflow.</p>

  <h2>What we believe</h2>
  <ul>
    <li><strong>Deliberate, not fast.</strong> Calm precision over speed. The value is in the judgment.</li>
    <li><strong>Plain and precise.</strong> Clarity beats cleverness. We use the simplest accurate word.</li>
    <li><strong>Honest about uncertainty.</strong> Good counsel names its confidence and its caveats.</li>
    <li><strong>On your side.</strong> We exist to help someone decide — not to impress them.</li>
  </ul>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Trust & Methodology', SITE_URL, path),
  faqJsonLd(FAQ),
  {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: 'How Multi-Model AI Deliberation Works',
    description,
    author: { '@type': 'Organization', name: 'LLM Fusion' },
    publisher: { '@type': 'Organization', name: 'LLM Fusion' },
    datePublished: '2026-01-01',
    dateModified: new Date().toISOString().slice(0, 10),
    citation: [
      'Du et al., "Improving Factuality and Reasoning in Language Models through Multiagent Debate", MIT, 2024',
      'Artificial Analysis, 2026 LLM Divergence Study',
    ],
  },
];
export default meta;

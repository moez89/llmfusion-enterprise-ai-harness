import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/benchmarks';
const title = 'AI Model Benchmarks 2026 — Live Scores + Council Composite | LLM Fusion';
const description = 'Compare frontier AI models on Intelligence Index, GPQA Diamond, MATH-500, LiveCodeBench, MMLU-Pro, AIME 2025 — then build a council and see its ceiling.';
const ogTitle = 'AI model benchmarks — plus the one number no one else publishes.';

const SUITES = [
  ['intelligence_index', 'Intelligence Index'],
  ['gpqa_diamond',       'GPQA Diamond'],
  ['math_500',           'MATH-500'],
  ['livecodebench',      'LiveCodeBench'],
  ['mmlu_pro',           'MMLU-Pro'],
  ['aime_2025',          'AIME 2025'],
];

const FAQ = [
  { q: 'How often are benchmarks updated?',           a: 'Weekly. We refresh scores from Artificial Analysis, LiveCodeBench, and lab-published reports. Each row shows a last-updated date.' },
  { q: 'Where do the scores come from?',              a: 'Third-party sources where they exist (Artificial Analysis, LiveCodeBench leaderboards), and lab-published model cards otherwise. We never average vendor charts.' },
  { q: 'Why is a cell blank?',                        a: 'If a row is blank, the lab has not released a score and the third-party benchmark has not run them yet. We do not fabricate numbers.' },
  { q: 'How is the Council Ceiling calculated?',      a: 'For each suite, we take the maximum score across the models you selected. It represents the upper bound on what a synthesis chairman could weave from the council\'s responses.' },
  { q: 'Can I run my own benchmark on these models?', a: 'Yes. Sign up free, build a custom council, and run your own prompts side by side.' },
  { q: 'Why not trust vendor benchmarks?',            a: 'Every lab publishes the suites where it wins. The defense is cross-referencing multiple suites and weighting newer, contamination-resistant ones higher.' },
];

function jsonLd(meta, siteUrl) {
  return [
    webPageJsonLd(meta, siteUrl),
    breadcrumbJsonLd('Benchmarks', siteUrl, path),
    faqJsonLd(FAQ),
    {
      '@context': 'https://schema.org',
      '@type': 'Dataset',
      name: 'LLM Fusion Benchmark Dataset',
      description: 'Comparative benchmark dataset for frontier LLMs across OpenAI, Anthropic, Google, Meta, Mistral, DeepSeek, Qwen, xAI, Moonshot, Cohere, and Zhipu. Combines Intelligence Index, GPQA Diamond, MATH-500, LiveCodeBench, MMLU-Pro, AIME 2025 — plus a derived Council Composite (the maximum score per suite across a user-selected council).',
      keywords: ['LLM benchmarks', 'AI model comparison', 'GPT-5.1', 'Claude Opus 4.7', 'Gemini 3 Pro', 'Grok 4', 'DeepSeek V4', 'Council Composite', 'multi-model AI'],
      creator: { '@type': 'Organization', name: 'LLM Fusion', url: siteUrl },
      distribution: [{ '@type': 'DataDownload', encodingFormat: 'text/html', contentUrl: `${siteUrl}${path}` }],
      variableMeasured: ['Intelligence Index', 'GPQA Diamond', 'MATH-500', 'LiveCodeBench', 'MMLU-Pro', 'AIME 2025', 'Council Composite (derived)'],
      temporalCoverage: '2025/2026',
      isAccessibleForFree: true,
      datePublished: '2026-01-01',
      dateModified: new Date().toISOString().slice(0, 10),
    },
  ];
}

function renderStatic({ benchmarks = [] }) {
  const rows = benchmarks.map(r => `
    <tr>
      <td><strong>${esc(r.display_name)}</strong><br><small>${esc(r.provider)}</small></td>
      ${SUITES.map(([k]) => `<td>${r[k] != null ? Number(r[k]).toFixed(1) : '&mdash;'}</td>`).join('')}
      <td>${r.context_window ? `${Math.round(r.context_window / 1000)}k` : '&mdash;'}</td>
      <td>${r.last_updated ? new Date(r.last_updated).toISOString().slice(0, 10) : '&mdash;'}</td>
    </tr>`).join('');

  return staticChrome(`
${staticNav('Benchmarks')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">LIVE BENCHMARKS</p>
  <h1>AI model benchmarks — plus the one number no one else publishes.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">Intelligence Index, GPQA Diamond, MATH-500, LiveCodeBench, MMLU-Pro, AIME 2025 — refreshed as labs publish. Then build a council and see how its <em>ceiling</em> compares to the best individual model.</p>
  <p>
    <a href="/signup?ref=benchmarks-hero" style="display:inline-block;background:#d97757;color:#141413;padding:14px 28px;border-radius:4px;text-decoration:none;font-weight:600;margin-right:12px;">Run your own benchmark</a>
    <a href="#council-builder" style="display:inline-block;border:1px solid #141413;color:#141413;padding:13px 27px;border-radius:4px;text-decoration:none;font-weight:600;">Try the council builder</a>
  </p>

  <h2 id="table">Full benchmark table</h2>
  <table>
    <thead>
      <tr>
        <th>Model</th>
        ${SUITES.map(([, l]) => `<th>${l}</th>`).join('')}
        <th>Context</th>
        <th>Updated</th>
      </tr>
    </thead>
    <tbody>${rows || '<tr><td colspan="9">Benchmark data is loading.</td></tr>'}</tbody>
  </table>

  <h2>What each benchmark measures</h2>
  <ul>
    <li><strong>Intelligence Index</strong> — Artificial Analysis composite. Best single-number proxy for general capability.</li>
    <li><strong>GPQA Diamond</strong> — graduate-level science Q&amp;A; experts score ~65%+ on this hard subset.</li>
    <li><strong>MATH-500</strong> — competition math; tests step-by-step reasoning, not pattern matching.</li>
    <li><strong>LiveCodeBench</strong> — competitive programming released AFTER each model's training cutoff; resistant to contamination.</li>
    <li><strong>MMLU-Pro</strong> — expert-domain reasoning across 14 disciplines; the harder successor to MMLU.</li>
    <li><strong>AIME 2025</strong> — American Invitational Math Exam 2025; recent enough to be unseen by most training corpora.</li>
  </ul>

  <h2>The Council Ceiling — the number no one else publishes</h2>
  <p>For each benchmark suite, we compute the maximum score across the council members you select. That number is the upper bound on what a synthesis chairman could produce from the council's responses. A council of 4 frontier models routinely beats the best individual model on 4 or 5 of the 6 suites simultaneously — that gap is the value of multi-model deliberation, made empirical.</p>

  <h2>How to read the live numbers</h2>
  <p>A model that wins Intelligence Index but loses LiveCodeBench is great at reasoning narratives, weak at producing working code under time pressure. A model that wins MATH-500 but loses MMLU-Pro is strong at math-shape problems, weaker on cross-domain knowledge. <strong>No model wins everything.</strong></p>
  <blockquote>A model dominating only one suite is suspicious. A model in the top quartile of three suites is real.</blockquote>

  <h2>Why not trust vendor benchmarks</h2>
  <p>Every lab publishes the suites where they win, and trains extensively to win specific benchmarks. The way to spot this is to look for live benchmarks released after the model's training cutoff (LiveCodeBench, AIME 2025) and to cross-reference multiple suites. A model dominating only one suite is suspicious; a model in the top quartile of three suites is real.</p>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  ${staticFooter('https://llmfusion.app', path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = jsonLd(meta, 'https://llmfusion.app');
export default meta;

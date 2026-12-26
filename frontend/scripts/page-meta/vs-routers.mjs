import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/vs-routers';
const title = 'LLM Fusion vs LLM Routers — Routing vs Deliberation | LLM Fusion';
const description = 'LLM routers like Martian and Not Diamond pick one model per query. Counsel makes all of them answer, then synthesises. See the side-by-side comparison.';
const ogTitle = 'Routing picks one voice. Counsel convenes the room.';

const ROWS = [
  ['Models per query',       '1 (best match)',                '3–12 (your choice)'],
  ['Output',                  'Single model response',         'Synthesised answer'],
  ['Confidence signal',       'None',                          'Agreement %, per-model attribution'],
  ['Reasoning trace',         'None',                          'Full peer review available'],
  ['Hallucination check',     'None',                          'Cross-model verification'],
  ['Best for',                'Cost optimisation',             'Decision quality'],
  ['Latency',                 '~30ms added',                   '~3–4s total'],
  ['Cost',                    'Lower per query',               'Higher per query, lower per mistake'],
];

const FAQ = [
  { q: 'Is Counsel a replacement for a router?',     a: 'No — they solve different problems. Use a router for cost-sensitive volume; use Counsel for decision-quality work. Many teams use both.' },
  { q: 'How does Counsel\'s latency compare?',       a: 'Stage 1 runs every member in parallel, so total wall-clock is dominated by the slowest member plus a synthesis pass. Typical end-to-end is 3–4 seconds for a 4-member council.' },
  { q: 'Can I keep my existing router and add Counsel?', a: 'Yes. A common pattern: route the easy 95% of traffic to a router; send the high-stakes 5% to Counsel. The cost delta is negligible at that mix; the quality lift is large.' },
];

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('vs. LLM Routers')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">COUNSEL VS ROUTING</p>
  <h1>Routing picks one voice. Counsel convenes the room.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">LLM routers optimise which model answers your question. Counsel makes all of them answer — then deliberates. Two products, two problems.</p>
  <p>
    <a href="/signup?ref=vsrouters-hero" style="display:inline-block;background:#d97757;color:#141413;padding:14px 28px;border-radius:4px;text-decoration:none;font-weight:600;margin-right:12px;">Get API Key</a>
    <a href="#table" style="color:#d97757;text-decoration:none;font-weight:600;">See the comparison &rarr;</a>
  </p>

  <h2>The core difference</h2>
  <p><strong>A router</strong> uses a small classifier model to pick the best single LLM for your prompt, then forwards the prompt to that one model. The output is whatever that one model produces. There is no second opinion, no cross-check, no confidence signal — if the router picks wrong, the answer is wrong and you have no way to tell.</p>
  <p><strong>A council</strong> sends the prompt to multiple models in parallel. Each responds independently. They then review each other's responses anonymously and rank them on accuracy, completeness, and reasoning. A designated chairman synthesises the final answer with confidence scores and per-model attribution.</p>

  <h2 id="table">Side by side</h2>
  <table>
    <thead><tr><th></th><th>LLM Router</th><th>LLM Fusion</th></tr></thead>
    <tbody>
      ${ROWS.map(([d, r, c]) => `<tr><td><strong>${esc(d)}</strong></td><td>${esc(r)}</td><td><strong>${esc(c)}</strong></td></tr>`).join('')}
    </tbody>
  </table>

  <h2>When each one is right</h2>
  <h3>Use a router when…</h3>
  <ul>
    <li>Volume matters more than depth.</li>
    <li>Tokens are your primary cost concern.</li>
    <li>The task is well-defined and low-stakes.</li>
    <li>You're optimising a chat product where the bar is "good enough".</li>
  </ul>
  <h3>Use Counsel when…</h3>
  <ul>
    <li>The answer shapes a decision.</li>
    <li>A hallucination would be costly.</li>
    <li>You need to know how confident the AI really is.</li>
    <li>You can defend "we asked 4 models" to a stakeholder reviewing the call.</li>
  </ul>
  <blockquote>Routing saves money. Counsel saves decisions. Most production AI stacks need both.</blockquote>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('vs. LLM Routers', SITE_URL, path),
  faqJsonLd(FAQ),
];
export default meta;

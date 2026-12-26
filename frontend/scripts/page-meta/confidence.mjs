import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/confidence';
const title = 'AI Confidence Scores & Transparency — The Disagreement Is the Signal | LLM Fusion';
const description = 'See where AI models agree, where they diverge, and why the synthesis chose what it chose. Full reasoning traces and confidence scores with every council response.';
const ogTitle = 'The disagreement is the signal.';

const FAQ = [
  { q: 'How is the agreement percentage calculated?', a: 'It reflects the share of council members whose response converges on the synthesised answer. 4/4 means full agreement; lower percentages name where the dissent lies.' },
  { q: 'What is a reasoning trace?',                   a: 'Each council response includes the individual model answers, the anonymous peer review scores, and a per-model attribution of which views shaped the synthesis.' },
  { q: 'When does dissent matter most?',               a: 'When agreement is in the 50-80% band. The dissent usually contains the most operative caveat — a specific edge case other models missed.' },
  { q: 'Can confidence scores be wrong?',              a: 'Yes. They report intra-council convergence, not ground truth. A 100%-agreement answer can still be wrong if every model shares the same blind spot. That is why we ship the reasoning trace alongside.' },
];

const SITE_URL = 'https://llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('Confidence & Transparency')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">CONFIDENCE &amp; TRANSPARENCY</p>
  <h1>The disagreement is the signal.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">Every other AI gives you an answer. Counsel gives you an answer — and shows you where the models agreed, where they diverged, and why the synthesis chose what it chose.</p>
  <p>
    <a href="/signup?ref=confidence-hero" style="display:inline-block;background:#d97757;color:#141413;padding:14px 28px;border-radius:4px;text-decoration:none;font-weight:600;margin-right:12px;">See it in your own queries</a>
    <a href="/benchmarks" style="color:#d97757;text-decoration:none;font-weight:600;">View benchmarks &rarr;</a>
  </p>

  <h2>What a council response looks like</h2>
  <p>A council response is one answer accompanied by three pieces of metadata other AI APIs don't surface:</p>
  <ul>
    <li><strong>Council agreement (%)</strong> — the share of members whose response converges on the synthesised answer.</li>
    <li><strong>Per-model attribution</strong> — which model's view contributed which piece of the final answer.</li>
    <li><strong>Reasoning trace</strong> — every individual response, every anonymous peer-review score, and a record of any dissents the synthesis incorporated as caveats.</li>
  </ul>

  <h2>Why disagreement matters</h2>
  <p><strong>4/4 agree</strong> — high confidence. The synthesis is strong. Act on it.</p>
  <p><strong>3/4 agree, 1 dissents</strong> — the dissent might contain the most important nuance. The synthesis lifts it into a named caveat.</p>
  <p><strong>2/2 split</strong> — a genuinely contested question. The synthesis names the trade-off; you make the call.</p>
  <blockquote>Agreement is confidence. Disagreement is a caveat worth naming. A single model gives you the answer; a council gives you the answer plus its own measure of certainty.</blockquote>

  <h2>The interactive demo</h2>
  <p>The live page includes three example queries you can step through — a system-architecture question (3/4 + caveat), a legal question (3/4 strong support), and an under-specified question where the council does not converge and the synthesis becomes a decision tree. Try them in your own dashboard after signing up.</p>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Confidence & Transparency', SITE_URL, path),
  faqJsonLd(FAQ),
];
export default meta;

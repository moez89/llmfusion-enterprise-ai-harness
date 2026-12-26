import { esc, breadcrumbJsonLd, webPageJsonLd, faqJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/models';
const title = 'Frontier LLMs for your council — Claude, GPT, Gemini, Grok & more | LLM Fusion';
const description = 'Mix and match frontier models from Anthropic, OpenAI, Google, xAI, Meta, Mistral, DeepSeek, Qwen, and more. Up to 12 council members + 1 chairman per query, in a single OpenAI-compatible API call.';
const ogTitle = 'Pick your council. Up to 12 models + 1 chairman.';

const FAQ = [
  { q: 'Which models are in the default council?',  a: 'GPT-5.1, Claude Sonnet 4.5, Gemini 3 Pro, Grok 4, Kimi K2.5, Qwen 3.6 Plus, and GLM 5.1. You can swap any of them, add others from the catalog, or save your own preset.' },
  { q: 'Can I bring my own API keys?',              a: 'No — Counsel runs through a single billing relationship to keep usage predictable. Per-model token costs are passed through transparently in the dashboard.' },
  { q: 'How many models can be in one council?',    a: 'Up to 12 council members plus 1 chairman — the same limit for every account. The chairman synthesises the council\'s responses and is never also a member.' },
  { q: 'Do you support open-source models?',        a: 'Yes — Llama 3.1 405B, Mistral, DeepSeek V4, Qwen, GLM, and Kimi are all available. Mixing closed and open in the same council is a common pattern for cost-aware quality.' },
];

const SITE_URL = 'https://llmfusion.app';

function renderStatic({ benchmarks = [] }) {
  const cards = benchmarks.map(r => `
    <div style="background:#fff;border:1px solid #e4e1d6;border-radius:6px;padding:16px;">
      <div style="font-size:10.5px;letter-spacing:1px;color:#d97757;text-transform:uppercase;">${esc(r.provider)}</div>
      <div style="font-weight:600;font-size:16px;margin-top:4px;">${esc(r.display_name)}</div>
      <div style="font-family:monospace;font-size:11px;color:#b0aea5;">${esc(r.model_id)}</div>
      <div style="margin-top:10px;font-size:12.5px;color:#3a3a37;">
        Context: ${r.context_window ? `${Math.round(r.context_window / 1000)}k` : '—'} ·
        Input: ${r.input_cost_per_m_cents != null ? `$${(r.input_cost_per_m_cents / 100).toFixed(2)}/M` : '—'} ·
        Intelligence: ${r.intelligence_index != null ? r.intelligence_index.toFixed(1) : '—'}
      </div>
    </div>`).join('');

  return staticChrome(`
${staticNav('Models')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">THE COUNCIL</p>
  <h1>Pick your council. Up to 12 models + 1 chairman.</h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 24px;">Mix and match frontier and specialist models to build the right council for your use case. Drop-in compatible with the OpenAI SDK.</p>
  <p>
    <a href="/signup?ref=models-hero" style="display:inline-block;background:#d97757;color:#141413;padding:14px 28px;border-radius:4px;text-decoration:none;font-weight:600;">Assemble your council</a>
  </p>

  <h2>The full catalog</h2>
  <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px;margin:16px 0 24px;">
    ${cards || '<p>Model catalog is loading.</p>'}
  </div>
  <p>See the live <a href="/benchmarks">benchmark scores</a> for any of these models.</p>

  <h2>Pre-built council presets</h2>
  <ul>
    <li><strong>Reasoning Council</strong> — Claude Opus 4.7, GPT-5.1, Gemini 3 Pro, Grok 4. Deep, multi-step reasoning.</li>
    <li><strong>Code Review</strong> — Claude Sonnet 4.5, GPT-5.1, DeepSeek V4, Qwen 3.6 Plus. Catches bugs across paradigms.</li>
    <li><strong>Research</strong> — All frontier models. Maximum breadth for literature review and fact-checking.</li>
    <li><strong>Cost-Aware</strong> — Kimi K2.5, Qwen 3.6 Plus, DeepSeek V4, GLM 5.1. Solid quality at minimal cost.</li>
  </ul>

  <h2>Frequently asked questions</h2>
  ${FAQ.map(f => `<details><summary>${esc(f.q)}</summary><p>${esc(f.a)}</p></details>`).join('')}

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Models', SITE_URL, path),
  faqJsonLd(FAQ),
];
export default meta;

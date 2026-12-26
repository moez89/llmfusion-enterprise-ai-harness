/**
 * Per-route static HTML prerender. Runs after `vite build`.
 *
 * Pattern: each page-meta descriptor exports its title/description/JSON-LD
 * and a renderStatic() returning a string of body HTML. We take the shipped
 * dist/index.html (the SPA shell), inject per-page meta + JSON-LD + a hidden
 * #static-seo-content block, and write to dist/<path>/index.html.
 *
 * The hidden block has the same copy the React app renders. A tiny inline
 * <script> adds .js-enabled to <html> before React boots, and a CSS rule in
 * index.css (`.js-enabled #static-seo-content { display:none !important }`)
 * hides the block instantly when JS is available. No double paint, no flicker.
 */

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import benchmarksMeta from './page-meta/benchmarks.mjs';
import confidenceMeta from './page-meta/confidence.mjs';
import vsRoutersMeta from './page-meta/vs-routers.mjs';
import vsSingleModelMeta from './page-meta/vs-single-model.mjs';
import useCasesMeta from './page-meta/use-cases.mjs';
import modelsMeta from './page-meta/models.mjs';
import methodologyMeta from './page-meta/methodology.mjs';
import faqMeta from './page-meta/faq.mjs';
import developersMeta from './page-meta/developers.mjs';
import privacyMeta from './page-meta/privacy.mjs';
import termsMeta from './page-meta/terms.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const DIST = path.join(ROOT, 'dist');
const SHELL_PATH = path.join(DIST, 'index.html');

const API_URL = process.env.VITE_API_URL || process.env.API_URL || 'https://api.llmfusion.app';
const SITE_URL = process.env.SITE_URL || 'https://llmfusion.app';

const PAGES = [
  benchmarksMeta,
  confidenceMeta,
  vsRoutersMeta,
  vsSingleModelMeta,
  useCasesMeta,
  modelsMeta,
  methodologyMeta,
  faqMeta,
  developersMeta,
  privacyMeta,
  termsMeta,
];

// ─── Data fetch ─────────────────────────────────────────────────────────────
async function fetchBenchmarks() {
  try {
    const res = await fetch(`${API_URL}/api/benchmarks/models`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn(`[prerender] benchmark fetch failed (${err.message}); falling back to local snapshot.`);
    try {
      const local = path.join(__dirname, 'page-meta', 'benchmarks-snapshot.json');
      const text = await fs.readFile(local, 'utf8');
      return JSON.parse(text);
    } catch {
      console.warn('[prerender] no snapshot found; benchmark page will prerender without table data.');
      return [];
    }
  }
}

// ─── Render helpers ─────────────────────────────────────────────────────────
function buildHead(meta) {
  const canonical = `${SITE_URL}${meta.path}`;
  const ogSlug = meta.path === '/' ? 'home' : meta.path.replace(/^\//, '');
  const ogImage = meta.ogImage || `${SITE_URL}/og/${ogSlug}.png`;
  const ogAlt = escapeHtml(meta.ogTitle || meta.title);
  const ld = (meta.jsonLd || []).map(
    block => `<script type="application/ld+json">${JSON.stringify(block).replace(/</g, '\\u003c')}</script>`
  ).join('\n    ');

  return `
    <title>${escapeHtml(meta.title)}</title>
    <meta name="description" content="${escapeHtml(meta.description)}" />
    <link rel="canonical" href="${canonical}" />
    <meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large" />

    <meta property="og:type" content="website" />
    <meta property="og:url" content="${canonical}" />
    <meta property="og:title" content="${escapeHtml(meta.ogTitle || meta.title)}" />
    <meta property="og:description" content="${escapeHtml(meta.description)}" />
    <meta property="og:image" content="${ogImage}" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta property="og:image:alt" content="${ogAlt}" />
    <meta property="og:site_name" content="LLM Fusion" />

    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="${escapeHtml(meta.ogTitle || meta.title)}" />
    <meta name="twitter:description" content="${escapeHtml(meta.description)}" />
    <meta name="twitter:image" content="${ogImage}" />
    <meta name="twitter:image:alt" content="${ogAlt}" />

    ${ld}`;
}

function injectInto(shell, meta, data) {
  // Replace <title> ... </title>
  let html = shell.replace(/<title>[\s\S]*?<\/title>/i, '');
  // Replace existing canonical and description tags
  html = html.replace(/<meta\s+name=["']description["'][\s\S]*?>/i, '');
  html = html.replace(/<link\s+rel=["']canonical["'][\s\S]*?>/i, '');
  html = html.replace(/<meta\s+property=["']og:[\s\S]*?>/gi, '');
  html = html.replace(/<meta\s+name=["']twitter:[\s\S]*?>/gi, '');

  // Inject our head block right before </head>
  html = html.replace('</head>', `${buildHead(meta)}\n  </head>`);

  // Inject the static SEO content + hydration class right after <body>
  const body = `
<script>document.documentElement.classList.add('js-enabled');</script>
<div id="static-seo-content">
${meta.renderStatic(data)}
</div>`;
  html = html.replace(/<body([^>]*)>/i, `<body$1>${body}`);

  return html;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// ─── Run ────────────────────────────────────────────────────────────────────
async function run() {
  const shell = await fs.readFile(SHELL_PATH, 'utf8');
  const benchmarks = await fetchBenchmarks();
  const data = { benchmarks, SITE_URL };

  for (const meta of PAGES) {
    const outDir = path.join(DIST, meta.path.replace(/^\//, ''));
    const outFile = path.join(outDir, 'index.html');
    const html = injectInto(shell, meta, data);
    await fs.mkdir(outDir, { recursive: true });
    await fs.writeFile(outFile, html);
    console.log(`[prerender] ${meta.path} → dist${meta.path}/index.html`);
  }
}

run().catch(err => {
  console.error('[prerender] failed:', err);
  process.exit(1);
});

/**
 * Build-time Open Graph tile generator. Runs during `npm run build`.
 *
 * For each marketing page it renders the HTML tile template (og-template.mjs)
 * to SVG with satori, rasterizes the SVG to a 1200×630 PNG with resvg, and
 * writes dist/og/<slug>.png. The per-page meta tags emitted by
 * generate-static-pages.mjs / index.html point at these files.
 *
 * Single source of truth: the same page-meta descriptors used by the prerender
 * step drive slugs, titles and subtitles here. Badge labels are mapped by path.
 */

import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import satori from 'satori';
import { html } from 'satori-html';
import { Resvg } from '@resvg/resvg-js';

import { renderTileHtml } from './og-template.mjs';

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
const OUT_DIR = path.join(ROOT, 'dist', 'og');
const FONT_DIR = path.join(__dirname, 'og-assets', 'fonts');

const WIDTH = 1200;
const HEIGHT = 630;

// Badge label per route (page-type eyebrow shown on the tile).
const BADGES = {
  '/': 'Multi-model deliberation',
  '/benchmarks': 'Benchmarks',
  '/confidence': 'Confidence',
  '/vs-routers': 'Comparison',
  '/vs-single-model': 'Comparison',
  '/use-cases': 'Use cases',
  '/models': 'Models',
  '/methodology': 'Methodology',
  '/faq': 'FAQ',
  '/developers': 'Developers',
  '/privacy': 'Legal',
  '/terms': 'Legal',
};

// Home tile (no page-meta descriptor — mirrors index.html).
const HOME = {
  path: '/',
  ogTitle: 'Ask a panel of frontier LLMs. Get one synthesized answer.',
  description: 'Multiple frontier models answer, peer-review each other anonymously, and a chairman synthesizes the best final answer.',
};

const PAGES = [
  HOME,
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

function slugFor(p) {
  return p === '/' ? 'home' : p.replace(/^\//, '');
}

async function loadFonts() {
  const files = [
    { file: 'Poppins-SemiBold.ttf', name: 'Poppins', weight: 600, style: 'normal' },
    { file: 'Poppins-Bold.ttf', name: 'Poppins', weight: 700, style: 'normal' },
    { file: 'Lora-Regular.woff', name: 'Lora', weight: 400, style: 'normal' },
  ];
  const fonts = [];
  for (const f of files) {
    const data = await fs.readFile(path.join(FONT_DIR, f.file));
    fonts.push({ name: f.name, data, weight: f.weight, style: f.style });
  }
  return fonts;
}

async function run() {
  const fonts = await loadFonts();
  await fs.mkdir(OUT_DIR, { recursive: true });

  for (const meta of PAGES) {
    const p = meta.path;
    const badge = BADGES[p] || 'LLM Fusion';
    const title = meta.ogTitle || meta.title;
    const subtitle = meta.description || '';

    const markup = html(renderTileHtml({ badge, title, subtitle }));
    const svg = await satori(markup, { width: WIDTH, height: HEIGHT, fonts });
    const png = new Resvg(svg, { fitTo: { mode: 'width', value: WIDTH } }).render().asPng();

    const outFile = path.join(OUT_DIR, `${slugFor(p)}.png`);
    await fs.writeFile(outFile, png);
    console.log(`[og] ${p} → dist/og/${slugFor(p)}.png`);
  }
}

run().catch(err => {
  console.error('[og] failed:', err);
  process.exit(1);
});

// ICP pages check: 9 for-* pages render wired + linked from home.
// Run from repo root: node tests/e2e/icp-check.cjs
const pw = require('playwright-core');
const http = require('http'); const fs = require('fs'); const path = require('path');
const ROOT = path.join(__dirname, '..', '..', 'deploy', 'fusion', 'cloudflare', 'pages');
const PAGES = {
  'for-law-firms':           'Governed AI for law firms',
  'for-accounting-firms':    'Governed AI for accounting',
  'for-fintechs':            'Governed AI for fintechs',
  'for-startups':            'Governed AI for startups',
  'for-ecommerce-brands':    'Governed AI for e-commerce brands',
  'for-agencies':            'Governed AI for agencies',
  'for-property-management': 'Governed AI for property management',
  'for-real-estate-developers': 'Governed AI for real estate developers',
  'for-shipping-logistics':  'Governed AI for shipping & logistics',
};
const MIME = {'.html':'text/html','.css':'text/css','.svg':'image/svg+xml','.js':'text/javascript','.png':'image/png'};
(async () => {
  const srv = http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split('?')[0]);
    if (p.endsWith('/')) p += 'index.html';
    const f = path.join(ROOT, p.replace(/^\/+/, ''));
    if (!f.startsWith(ROOT) || !fs.existsSync(f)) { res.writeHead(404); return res.end('nope'); }
    res.writeHead(200, {'Content-Type': MIME[path.extname(f)] || 'application/octet-stream'});
    fs.createReadStream(f).pipe(res);
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${srv.address().port}`;
  const b = await pw.chromium.launch({ executablePath: 'C:/Users/user/AppData/Local/ms-playwright/chromium-1228/chrome-win64/chrome.exe', noDefaultViewport: true });
  const page = await b.newPage({ viewport: { width: 1440, height: 900 } });
  let fail = 0;
  const err = (m) => { console.log('FAIL:', m); fail++; };
  for (const [slug, titleStart] of Object.entries(PAGES)) {
    try {
      const resp = await page.goto(`${base}/${slug}.html`, { waitUntil: 'load', timeout: 15000 });
      if (!resp || resp.status() !== 200) { err(`${slug} page missing (HTTP ${resp ? resp.status() : 'null'})`); continue; }
      const t = await page.title();          if (!t.startsWith(titleStart)) err(`${slug} title: ${t}`);
      const h1 = await page.locator('h1').first().innerText({ timeout: 5000 }).catch(() => ''); if (!h1) err(`${slug} h1 empty`);
      const desc = await page.getAttribute('meta[name="description"]', 'content'); if (!desc || desc.length < 60) err(`${slug} meta description missing/short`);
      const ph = await page.evaluate(() => (document.documentElement.innerHTML.match(/eu\.i\.posthog\.com/g) || []).length); if (ph < 1) err(`${slug} posthog snippet missing`);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); if (overflow > 1) err(`${slug} horizontal overflow ${overflow}px @1440`);
    } catch (e) { err(`${slug} threw: ${String(e).split('\n')[0]}`); }
  }
  await page.goto(`${base}/index.html`, { waitUntil: 'load', timeout: 15000 });
  const home = await page.content();
  for (const slug of Object.keys(PAGES)) if (!home.includes(`/${slug}"`)) err(`home does not link /${slug}`);
  // dropdown lives in a closed <details>; textContent drops hrefs — assert on its HTML
  const nav = await page.locator('.nav__dropdown-menu').first().evaluate(el => el.innerHTML).catch(() => '');
  for (const slug of Object.keys(PAGES)) if (!nav.includes(`/${slug}`)) err(`Solutions dropdown missing /${slug}`);
  const sm = fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8');
  for (const slug of Object.keys(PAGES)) if (!sm.includes(`/${slug}<`)) err(`sitemap missing /${slug}`);
  console.log(fail ? `\n${fail} FAILURES` : 'ALL CHECKS PASS');
  await b.close(); srv.close();
  process.exit(fail ? 1 : 0);
})();

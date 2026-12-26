const pw = require('playwright-core');
const fs = require('fs');
const path = require('path');
const B = 'http://127.0.0.1:8904';
const PAGES = path.resolve(__dirname, '../../deploy/fusion/cloudflare/pages');

function resolves(h) {
  // internal href -> file under PAGES (Pages serves pretty URLs: /about -> about.html, /blog/ -> blog/index.html)
  let p = decodeURIComponent(h.split('?')[0].split('#')[0]);
  if (p === '' || p === '/') return true;
  let f = path.join(PAGES, p.replace(/^\//, ''));
  if (f.endsWith(path.sep)) f += 'index.html';
  return fs.existsSync(f) || fs.existsSync(f + '.html');
}

async function main() {
  const b = await pw.chromium.launch({ executablePath: 'C:/Users/user/AppData/Local/ms-playwright/chromium-1228/chrome-win64/chrome.exe', args: ['--no-sandbox'] });
  const page = await b.newPage({ viewport: { width: 1440, height: 900 } });
  const results = [];
  // readiness
  for (let i = 0; i < 10; i++) { try { await page.goto(B + '/blog/', { waitUntil: 'domcontentloaded', timeout: 3000 }); break; } catch (e) { await new Promise(r => setTimeout(r, 500)); } }

  async function chk(url, fn, label) {
    await page.goto(B + url, { waitUntil: 'networkidle' });
    const r = await page.evaluate(fn);
    results.push(label + ' :: ' + (r.ok ? 'PASS' : 'FAIL ' + (r.why || '')));
  }
  const ovfFn = () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1;

  await chk('/blog/', () => ({ ok: document.querySelectorAll('.post-card').length === 3 && document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1, why: 'cards=' + document.querySelectorAll('.post-card').length + ' ovf=' + (document.documentElement.scrollWidth > document.documentElement.clientWidth) }), 'index 3 cards @1440');
  for (const [u, l] of [['/blog/11-percent-problem.html', 'post1'], ['/blog/harness-era.html', 'post2'], ['/blog/90-percent-never-shipped.html', 'post3']]) {
    await chk(u, () => ({ ok: !!document.querySelector('.article h1') && document.querySelector('footer') && document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1 && !document.body.innerHTML.includes('</footer></div>'), why: 'h1/ftr/ovf' }), l + ' article @1440');
  }
  await chk('/', () => { const s = document.querySelector('#segments'); return { ok: !!s && s.querySelectorAll('a[href^="/for-"]').length === 3, why: 'segments' }; }, 'landing ICP section');
  await chk('/', () => ({ ok: [...document.querySelectorAll('.nav__link')].some(a => a.getAttribute('href') === '/blog/') && [...document.querySelectorAll('footer a')].some(a => a.getAttribute('href') === '/blog/'), why: 'links' }), 'landing nav+footer Blog');
  await chk('/for-law-firms.html', () => ({ ok: [...document.querySelectorAll('a')].some(a => a.getAttribute('href') === '/blog/'), why: 'nav' }), 'campaign Blog link');
  await chk('/privacy.html', () => ({ ok: [...document.querySelectorAll('footer a')].some(a => a.getAttribute('href') === '/blog/') && [...document.querySelectorAll('.nav__link')].some(a => a.getAttribute('href') === '/blog/'), why: 'both' }), 'privacy Blog links');

  await page.setViewportSize({ width: 390, height: 844 });
  await chk('/blog/', () => ({ ok: document.querySelectorAll('.post-card').length === 3 && document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1, why: 'cards/ovf' }), 'blog index @390');
  await chk('/blog/harness-era.html', () => ({ ok: document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1, why: 'ovf' }), 'post2 @390');
  await chk('/', () => ({ ok: document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1, why: 'ovf' }), 'landing @390');

  await page.setViewportSize({ width: 1440, height: 900 });
  const dead = [];
  for (const u of ['/blog/', '/blog/11-percent-problem.html', '/blog/harness-era.html', '/blog/90-percent-never-shipped.html', '/']) {
    await page.goto(B + u, { waitUntil: 'networkidle' });
    const hrefs = await page.evaluate(() => [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')));
    for (const h of hrefs) {
      if (h.startsWith('http') || h.startsWith('#') || h.startsWith('mailto')) continue;
      if (!resolves(h)) dead.push(u + ' -> ' + h);
    }
  }
  console.log(dead.length ? 'DEAD LINKS: ' + JSON.stringify(dead, null, 1) : 'ALL internal links resolve');
  console.log(results.join('\n'));
  const fails = results.filter(r => r.includes('FAIL')).length;
  console.log(fails === 0 && dead.length === 0 ? 'ALL_CHECKS_PASS' : 'HAS_FAILURES:' + fails);
  await b.close();
}
main().catch(e => { console.error('CRASH', e.message); process.exit(1); });

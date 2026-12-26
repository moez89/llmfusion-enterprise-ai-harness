/**
 * Open Graph tile template (1200×630) rendered from HTML via satori.
 *
 * satori consumes an HTML string (through satori-html) but only understands
 * INLINE styles and a flexbox subset of CSS — no classes, no <style> blocks,
 * no CSS grid. Every container with more than one child must be display:flex.
 * All styling below is therefore inline and flex-based.
 *
 * Brand tokens mirror frontend/src/index.css :root and the dot-ring in
 * components/BrandMark.jsx.
 */

const BRAND = {
  charcoal: '#141413',
  cream: '#faf9f5',
  orange: '#d97757',
  blue: '#6a9bcc',
  lime: '#c0ff00',
  gold: '#c9a227',
  inkSoft: '#3a3a37',
  hair: '#e4e1d6',
};

const DOT_COLORS = [BRAND.orange, BRAND.blue, BRAND.lime];

// Ported verbatim from components/BrandMark.jsx: 12 dots (r=22) on a ring of
// radius 130 around (200,200), colors cycling orange/blue/lime, gold center r=30.
export function brandMarkSvg() {
  const dots = Array.from({ length: 12 }, (_, i) => {
    const rad = (i * 30 * Math.PI) / 180;
    const x = 200 + 130 * Math.sin(rad);
    const y = 200 - 130 * Math.cos(rad);
    const color = DOT_COLORS[i % 3];
    return `<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="22" fill="${color}" opacity="0.9" />`;
  }).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400">${dots}<circle cx="200" cy="200" r="30" fill="${BRAND.gold}" /></svg>`;
}

function svgDataUri(svg) {
  return `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// Auto-fit the headline so long titles don't overflow the canvas.
function headlineSize(title) {
  const len = title.length;
  if (len <= 28) return 66;
  if (len <= 42) return 56;
  if (len <= 58) return 48;
  if (len <= 78) return 42;
  return 37;
}

function clamp(s, max) {
  const str = String(s).trim();
  if (str.length <= max) return str;
  return str.slice(0, max - 1).replace(/\s+\S*$/, '') + '…';
}

/**
 * Returns the tile HTML string for one page.
 * @param {{ badge?: string, title: string, subtitle?: string }} opts
 */
export function renderTileHtml({ badge = '', title, subtitle = '' }) {
  const mark = svgDataUri(brandMarkSvg());
  const hSize = headlineSize(title);
  const sub = clamp(subtitle, 120);
  const badgeText = escapeHtml(String(badge).toUpperCase());
  const headline = escapeHtml(title);
  const subText = escapeHtml(sub);

  const dot = c => `<div style="display:flex;width:16px;height:16px;border-radius:16px;background:${c};margin-left:10px;"></div>`;

  return `<div style="display:flex;flex-direction:column;width:1200px;height:630px;background:${BRAND.cream};padding:74px 78px;position:relative;font-family:'Poppins';">
  <div style="display:flex;position:absolute;top:0;left:0;width:1200px;height:12px;background:${BRAND.orange};"></div>
  <img src="${mark}" style="position:absolute;top:290px;left:820px;width:520px;height:520px;opacity:0.08;" />

  <div style="display:flex;align-items:center;">
    <img src="${mark}" style="width:66px;height:66px;" />
    <div style="display:flex;margin-left:20px;font-size:32px;font-weight:600;color:${BRAND.charcoal};letter-spacing:-0.5px;">LLM Fusion</div>
  </div>

  <div style="display:flex;flex-direction:column;flex-grow:1;justify-content:center;">
    <div style="display:flex;font-size:21px;font-weight:600;letter-spacing:3.5px;color:${BRAND.orange};">${badgeText}</div>
    <div style="display:flex;width:88px;height:5px;background:${BRAND.gold};border-radius:4px;margin-top:22px;margin-bottom:26px;flex-shrink:0;"></div>
    <div style="display:flex;font-size:${hSize}px;font-weight:700;color:${BRAND.charcoal};line-height:1.08;letter-spacing:-1.2px;max-width:1010px;">${headline}</div>
    ${subText ? `<div style="display:flex;margin-top:28px;font-size:27px;font-weight:400;font-family:'Lora';color:${BRAND.inkSoft};line-height:1.42;max-width:940px;">${subText}</div>` : ''}
  </div>

  <div style="display:flex;align-items:center;">
    <div style="display:flex;font-size:23px;font-weight:600;color:${BRAND.charcoal};letter-spacing:0.2px;">llmfusion.app</div>
    <div style="display:flex;align-items:center;margin-left:auto;">${dot(BRAND.orange)}${dot(BRAND.blue)}${dot(BRAND.lime)}</div>
  </div>
</div>`;
}

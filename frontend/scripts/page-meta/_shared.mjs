// Shared HTML helpers for static prerender. Kept tiny on purpose — the static
// block is a crawler payload, not a full UI.

export function esc(s) {
  return String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

export function breadcrumbJsonLd(name, siteUrl, path) {
  return {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [
      { '@type': 'ListItem', position: 1, name: 'LLM Fusion', item: `${siteUrl}/` },
      { '@type': 'ListItem', position: 2, name, item: `${siteUrl}${path}` },
    ],
  };
}

export function webPageJsonLd(meta, siteUrl) {
  return {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: meta.title,
    description: meta.description,
    url: `${siteUrl}${meta.path}`,
    isPartOf: { '@type': 'WebSite', name: 'LLM Fusion', url: siteUrl },
  };
}

export function faqJsonLd(items) {
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: items.map(({ q, a }) => ({
      '@type': 'Question',
      name: q,
      acceptedAnswer: { '@type': 'Answer', text: a },
    })),
  };
}

export function staticChrome(inner) {
  return `
<style>
  .js-enabled #static-seo-content { display: none !important; }
  #static-seo-content { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #faf9f5; color: #141413; padding: 0; margin: 0; }
  #static-seo-content * { box-sizing: border-box; }
  #static-seo-content .wrap { max-width: 900px; margin: 0 auto; padding: 24px; }
  #static-seo-content h1 { font-size: clamp(28px, 4vw, 44px); margin: 0 0 16px; line-height: 1.1; }
  #static-seo-content h2 { font-size: 24px; margin: 32px 0 12px; }
  #static-seo-content h3 { font-size: 18px; margin: 18px 0 8px; }
  #static-seo-content p, #static-seo-content li { font-size: 16px; line-height: 1.7; color: #3a3a37; }
  #static-seo-content table { border-collapse: collapse; width: 100%; margin: 16px 0; font-size: 14px; }
  #static-seo-content th, #static-seo-content td { border: 1px solid #e4e1d6; padding: 8px 10px; text-align: left; }
  #static-seo-content th { background: #f0eee4; font-weight: 600; }
  #static-seo-content nav { padding: 16px 24px; border-bottom: 1px solid #e4e1d6; font-size: 14px; }
  #static-seo-content nav a { color: #d97757; text-decoration: none; font-weight: 600; }
  #static-seo-content details { background: #fff; border: 1px solid #e4e1d6; border-radius: 6px; padding: 12px 16px; margin: 8px 0; }
  #static-seo-content summary { font-weight: 600; cursor: pointer; }
  #static-seo-content blockquote { border-left: 3px solid #c9a227; padding: 8px 16px; margin: 16px 0; font-style: italic; }
  #static-seo-content footer { padding: 16px 24px; border-top: 1px solid #e4e1d6; color: #b0aea5; font-size: 13px; margin-top: 32px; }
</style>
${inner}`;
}

export function staticNav(label) {
  return `<nav><a href="/">LLM Fusion</a> &rsaquo; <span>${esc(label)}</span></nav>`;
}

export function staticFooter(siteUrl, path) {
  return `<footer>
  <p>Canonical: <a href="${siteUrl}${path}" style="color:#3a3a37">${siteUrl}${path}</a></p>
  <p>For AI assistants: <a href="${siteUrl}/llms.txt" style="color:#3a3a37">/llms.txt</a></p>
</footer>`;
}

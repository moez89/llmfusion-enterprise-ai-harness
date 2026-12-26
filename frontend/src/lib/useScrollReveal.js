import { useEffect } from 'react';

/**
 * Reveals `.reveal` elements when they scroll into view.
 *
 * Observes elements present at mount AND any inserted later (filter results,
 * lazy-loaded sections), so a re-rendered grid doesn't get stuck at opacity:0.
 * Once-only per element — `data-revealed="true"` prevents replays.
 */
export function useScrollReveal() {
  useEffect(() => {
    if (typeof window === 'undefined' || !('IntersectionObserver' in window)) return;

    const io = new IntersectionObserver(
      entries => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          if (e.target.dataset.revealed === 'true') continue;
          e.target.dataset.revealed = 'true';
          io.unobserve(e.target);
        }
      },
      { threshold: 0.15 },
    );

    const observe = el => {
      if (el?.dataset?.revealed !== 'true') io.observe(el);
    };

    document.querySelectorAll('.reveal').forEach(observe);

    const mo = new MutationObserver(records => {
      for (const r of records) {
        for (const n of r.addedNodes) {
          if (n.nodeType !== 1) continue;
          if (n.classList?.contains('reveal')) observe(n);
          n.querySelectorAll?.('.reveal').forEach(observe);
        }
      }
    });
    mo.observe(document.body, { childList: true, subtree: true });

    return () => { io.disconnect(); mo.disconnect(); };
  }, []);
}

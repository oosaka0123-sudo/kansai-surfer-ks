(() => {
  'use strict';
  if (window.top !== window.self || document.getElementById('ks-scroll-progress')) return;
  const bar = document.createElement('div');
  bar.id = 'ks-scroll-progress';
  bar.setAttribute('aria-hidden', 'true');
  document.body.append(bar);
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let frame = 0;
  const update = () => {
    frame = 0;
    const root = document.scrollingElement || document.documentElement;
    const max = root.scrollHeight - root.clientHeight;
    bar.style.transform = 'scaleX(' + (max > 0 ? Math.max(0, Math.min(1, root.scrollTop / max)) : 0) + ')';
  };
  const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };
  addEventListener('scroll', schedule, { passive: true });
  addEventListener('resize', schedule, { passive: true });
  addEventListener('pageshow', schedule);
  if ('ResizeObserver' in window) new ResizeObserver(schedule).observe(document.body);
  update();
  if (!('IntersectionObserver' in window) || !Element.prototype.animate) return;
  const cards = '.forecast-card-wrap,.best-spot-card,.spot-mini,.stats-card,.umitenki-card,.local-tips,.profile-grid > *,.spot-card,.blog-eyecatch-card,.blog-card,.wave-report-card,.cam-link,.card-link,.p-card,.fac-card,.course-card,.route-card,.gear-item,.ln-card,.ln-big,.policy-box,.value-card,.about-card';
  const sections = '.section,.sec,.about-section,.main-forecast-section,.all-spots-section,.wave-report-section,.article-content,.form-intro,.contact-cta,.seo-intro';
  const selector = cards + ',' + sections;
  const excluded = 'header,nav,footer,.mobile-menu,.floating-line,.reveal,.aos-init,[data-aos],.hero,.top-hero,.hero-ks,[role="dialog"],[hidden]';
  const observed = new WeakSet();
  const running = new Set();
  function eligible(el) {
    if (el.closest(excluded) || el.parentElement?.closest(cards)) return false;
    if (!el.matches(cards) && el.querySelector(cards)) return false;
    if (el.querySelector('iframe,canvas,form,[role="dialog"]')) return false;
    if (el.querySelector('video') && !el.matches('.wave-report-card')) return false;
    if (el.closest('.spot-hero') && !el.matches('.stats-card')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' && s.opacity === '1' &&
      s.position !== 'fixed' && s.position !== 'sticky' && s.animationName === 'none' &&
      s.transform === 'none' && (!s.translate || s.translate === 'none');
  }
  const io = new IntersectionObserver(entries => {
    let stagger = 0;
    for (const {target: el, isIntersecting} of entries) {
      if (!isIntersecting) continue;
      io.unobserve(el);
      if (motion.matches || !eligible(el) || el.matches(':focus-within')) continue;
      const supportsTranslate = CSS.supports('translate', '0 24px');
      const keyframes = supportsTranslate
        ? [{opacity: 0.2, translate: '0 24px'}, {opacity: 1, translate: '0 0'}]
        : [{opacity: 0.2, transform: 'translateY(24px)'}, {opacity: 1, transform: 'translateY(0)'}];
      const animation = el.animate(keyframes,
        {duration: 600, delay: Math.min(stagger++, 4) * 85, easing: 'cubic-bezier(.22,.61,.36,1)', fill: 'backwards'});
      running.add(animation);
      animation.onfinish = animation.oncancel = () => running.delete(animation);
    }
  }, {threshold: 0, rootMargin: '0px 0px -12px 0px'});
  function scan(root) {
    const list = root.matches?.(selector) ? [root, ...root.querySelectorAll(selector)] : root.querySelectorAll(selector);
    for (const el of list) {
      if (observed.has(el) || motion.matches || !eligible(el)) continue;
      const rect = el.getBoundingClientRect();
      if (rect.height < 1 || rect.bottom <= 0) continue;
      observed.add(el);
      if (rect.top < innerHeight * 0.8) continue;
      io.observe(el);
    }
  }
  scan(document);
  new MutationObserver(records => {
    for (const record of records) {
      for (const node of record.addedNodes) if (node.nodeType === 1) scan(node);
      const parent = record.target.closest?.(selector);
      if (parent) scan(parent);
    }
    schedule();
  }).observe(document.body, {childList: true, subtree: true});
  motion.addEventListener?.('change', () => { if (motion.matches) { io.disconnect(); for (const a of running) a.cancel(); } });
  document.addEventListener('focusin', e => { for (const a of running) if (a.effect.target.contains(e.target)) a.cancel(); });
})();

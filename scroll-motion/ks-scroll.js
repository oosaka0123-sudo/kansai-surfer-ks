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
  const cards = '.forecast-card-wrap,.best-spot-card,.spot-card,.blog-eyecatch-card,.blog-card,.wave-report-card,.cam-link,.card-link,.p-card,.fac-card,.course-card,.route-card,.gear-item,.ln-card,.ln-big,.policy-box,.value-card,.about-card';
  const sections = '.section,.sec,.about-section,.main-forecast-section,.all-spots-section,.wave-report-section,.article-content,.form-intro,.contact-cta,.seo-intro';
  const selector = cards + ',' + sections;
  const excluded = 'header,nav,footer,.mobile-menu,.floating-line,.reveal,.aos-init,[data-aos],.hero,.top-hero,.spot-hero,.hero-ks,[role="dialog"],[hidden]';
  const observed = new WeakSet();
  const running = new Set();
  function eligible(el) {
    if (el.closest(excluded) || el.parentElement?.closest(cards)) return false;
    if (!el.matches(cards) && el.querySelector(cards)) return false;
    if (el.querySelector('iframe,canvas,video,form,[role="dialog"]')) return false;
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
      const animation = el.animate([{opacity: 0, translate: '0 15px'}, {opacity: 1, translate: '0 0'}],
        {duration: 500, delay: Math.min(stagger++, 4) * 65, easing: 'cubic-bezier(.22,.61,.36,1)', fill: 'backwards'});
      running.add(animation);
      animation.onfinish = animation.oncancel = () => running.delete(animation);
    }
  }, {threshold: 0, rootMargin: '0px 0px -12px 0px'});
  function scan(root) {
    const list = root.matches?.(selector) ? [root, ...root.querySelectorAll(selector)] : root.querySelectorAll(selector);
    for (const el of list) {
      if (observed.has(el)) continue;
      observed.add(el);
      if (motion.matches || !eligible(el) || el.getBoundingClientRect().top < innerHeight) continue;
      io.observe(el);
    }
  }
  scan(document);
  new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) if (node.nodeType === 1) scan(node);
    schedule();
  }).observe(document.body, {childList: true, subtree: true});
  motion.addEventListener?.('change', () => { if (motion.matches) { io.disconnect(); for (const a of running) a.cancel(); } });
  document.addEventListener('focusin', e => { for (const a of running) if (a.effect.target.contains(e.target)) a.cancel(); });
})();

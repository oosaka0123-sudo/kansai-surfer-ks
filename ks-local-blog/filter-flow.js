/* 関西サーファーKS 地域ブログの一覧だけで使う。動かなくても、タグは指で送って選べる。
   local-blog.js とは別ファイル（local-blog.js を変えると全地点ページの版番号も変わるため）。 */
(function () {
  "use strict";
  /* 地域タグの列をゆっくり流す。右端まで行ったら少し止まって先頭へ戻る。
   触る・ホイール・マウスを載せる・キーボードで選ぶ間は止まり、離して少したつと続きから流れる。
   端末で「視差効果を減らす」が有効なときと、地域を選んでいるときは流さない。 */
  var nav = document.querySelector(".klb-filters");
  var FLOW_SPEED = 24, FLOW_HOLD = 2000, FLOW_RESUME = 4000;
  if (!nav || !window.requestAnimationFrame) return;
  var reduced = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  var pos = nav.scrollLeft, last = 0, waitUntil = 0, returning = false, touching = false, hovering = false;
  function hold(ms) { waitUntil = performance.now() + ms; returning = false; }
  function release() { touching = false; hold(FLOW_RESUME); }
  nav.addEventListener("pointerdown", function () { touching = true; });
  nav.addEventListener("touchstart", function () { touching = true; }, { passive: true });
  /* 指で横に送ると pointercancel が先に来るので、指が離れたかは touchend で見る。 */
  window.addEventListener("pointerup", function () { if (touching) release(); });
  window.addEventListener("pointercancel", function (e) { if (touching && e.pointerType !== "touch") release(); });
  nav.addEventListener("touchend", release);
  nav.addEventListener("touchcancel", release);
  nav.addEventListener("wheel", function () { hold(FLOW_RESUME); }, { passive: true });
  nav.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") hovering = true; });
  nav.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") hovering = false; });
  function keyboardFocus() {
    try { return !!nav.querySelector(":focus-visible"); } catch (e) { return nav.contains(document.activeElement); }
  }
  /* 選択中の地域は local-blog.js が aria-pressed に入れる。data-region が空なら「すべて」。 */
  function regionChosen() {
    return !!nav.querySelector('[aria-pressed="true"]:not([data-region=""])');
  }
  function frame(now) {
    requestAnimationFrame(frame);
    var dt = Math.min(now - last, 100), max = nav.scrollWidth - nav.clientWidth;
    last = now;
    /* 自分が置いた位置と違えば、利用者が動かしている（慣性スクロールも含む）。 */
    if (Math.abs(nav.scrollLeft - pos) > 2) { pos = nav.scrollLeft; hold(FLOW_RESUME); return; }
    if (max <= 1 || reduced.matches || touching || hovering || regionChosen() || now < waitUntil || keyboardFocus()) return;
    if (returning) {
      pos = Math.max(0, pos - Math.max(pos * dt / 250, 1));
      if (pos === 0) hold(FLOW_HOLD);
    } else {
      pos = Math.min(max, pos + FLOW_SPEED * dt / 1000);
      if (pos === max) { hold(FLOW_HOLD); returning = true; }
    }
    nav.scrollLeft = pos;
  }
  hold(FLOW_HOLD);
  requestAnimationFrame(function (now) { last = now; frame(now); });
})();

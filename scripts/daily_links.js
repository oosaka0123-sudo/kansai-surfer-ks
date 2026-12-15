/* 関西サーフ日誌の導線（/daily/ks-daily-links.js）
 * Built into /daily/ by scripts/daily_blog.py and loaded by one script tag:
 *   <script defer src="/daily/ks-daily-links.js" data-ks-daily="blog"></script>          ブログ一覧
 *   <script defer src="/daily/ks-daily-links.js" data-ks-daily="spot:isonoura"></script> 各スポット
 * Reads /daily/index.json (only uploaded after every article URL was verified).
 * If the index cannot be read or has nothing to show, nothing is added to the page.
 * Colors come from the site's navy palette variables, with the same values as fallbacks.
 */
(function () {
  'use strict';
  var me = document.currentScript;
  var mode = me && me.getAttribute('data-ks-daily');
  if (!mode) return;
  var SPOTS = {
    isonoura: '磯ノ浦', kounohama: '国府の浜', ikumi: '生見', komatsu: '小松海岸', irago: '伊良湖',
    shizunami: '静波', hamadutu: '浜詰', takahama: '高浜', hakuto: '白兎'
  };
  // The diary box sits at the bottom: on a spot page right after its related-blog grid,
  // on the blog list just above the site footer; with neither, nothing is shown.
  var GRIDS = {
    isonoura: 'isonouraBlogGrid', kounohama: 'kounohamaBlogGrid', komatsu: 'komatsuSpotBlogGrid',
    ikumi: 'ikumiBlogGrid', hakuto: 'hakutoSpotBlogGrid', irago: 'iragoSpotBlogGrid',
    shizunami: 'shizunamiBlogGrid'
  };
  var URL_RE = /^\/daily\/20\d\d-\d\d-\d\d\/(gpt\/)?$/;
  var CSS = '.ks-daily{margin:0 0 28px;padding:18px 18px 16px;border:1px solid var(--line,rgba(242,234,217,0.13));'
    + 'background:var(--ink-deep,#061220);color:var(--cream,#f2ead9);line-height:1.75;text-align:left}'
    + '.ks-daily *{box-sizing:border-box}'
    + '.ks-daily-eyebrow{font-family:"JetBrains Mono",monospace;font-size:.68rem;letter-spacing:.15em;color:var(--coral-soft,#f28060);margin:0 0 4px}'
    + '.ks-daily-head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:6px 16px;margin:0 0 10px}'
    + '.ks-daily-title{font-family:"Shippori Mincho B1",serif;font-weight:800;font-size:1.2rem;margin:0;color:var(--cream,#f2ead9)}'
    + '.ks-daily-more{color:var(--coral-soft,#f28060);font-size:.85rem;font-weight:700;text-decoration:none;white-space:nowrap}'
    + '.ks-daily-list{list-style:none;margin:0;padding:0}'
    + '.ks-daily-list li{border-top:1px solid var(--line,rgba(242,234,217,0.13));padding:10px 0;margin:0}'
    + '.ks-daily-date{display:block;font-size:.75rem;color:var(--teal-pale,#88b1b6)}'
    + '.ks-daily-link{color:var(--cream,#f2ead9);font-weight:700;text-decoration:none}'
    + '.ks-daily-link:hover{color:var(--coral-soft,#f28060)}'
    + '.ks-daily-sum{margin:2px 0 0;font-size:.82rem;color:var(--cream-soft,#e8dcc4)}'
    + '.ks-daily-tag{display:inline-block;font-size:.66rem;font-weight:700;background:var(--coral-soft,#f28060);color:var(--ink-deep,#061220);padding:0 6px;margin-left:6px;vertical-align:1px}';

  function text(value) { return typeof value === 'string' ? value : ''; }
  function el(tag, cls, content) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (content) node.textContent = content;
    return node;
  }
  function entries(day) {
    if (!day || !/^20\d\d-\d\d-\d\d$/.test(text(day.date)) || !Array.isArray(day.entries)) return [];
    return day.entries.filter(function (e) {
      return e && URL_RE.test(text(e.url)) && text(e.title) && (e.version === 'claude' || e.version === 'gpt');
    }).sort(function (a, b) { return (a.version === 'claude' ? 0 : 1) - (b.version === 'claude' ? 0 : 1); });
  }
  function item(day, entry, withSummary) {
    var li = el('li');
    li.appendChild(el('span', 'ks-daily-date', text(day.date_label) || day.date));
    var a = el('a', 'ks-daily-link', entry.title);
    a.href = entry.url;
    li.appendChild(a);
    if (entry.version === 'gpt') li.appendChild(el('span', 'ks-daily-tag', 'GPT版'));
    if (withSummary && text(entry.summary)) li.appendChild(el('p', 'ks-daily-sum', entry.summary));
    return li;
  }
  function box(heading, label) {
    if (!document.getElementById('ksDailyStyle')) {
      var style = el('style');
      style.id = 'ksDailyStyle';
      style.textContent = CSS;
      document.head.appendChild(style);
    }
    var root = el('div', 'ks-daily');
    root.setAttribute('data-ks-daily-box', '1');
    root.appendChild(el('p', 'ks-daily-eyebrow', 'KANSAI SURF DIARY'));
    var head = el('div', 'ks-daily-head');
    head.appendChild(el('h3', 'ks-daily-title', heading));
    var more = el('a', 'ks-daily-more', label);
    more.href = '/daily/';
    head.appendChild(more);
    root.appendChild(head);
    var list = el('ul', 'ks-daily-list');
    root.appendChild(list);
    return { root: root, list: list };
  }

  function renderBlog(index) {
    var grid = document.getElementById('postGrid');
    var footer = document.querySelector('body > footer');
    if (!footer && !(grid && grid.parentNode)) return;
    var picked = [];
    index.days.forEach(function (day) {
      var list = entries(day);
      if (list.length && picked.length < 3) picked.push([day, list[0]]);
    });
    if (!picked.length) return;
    var b = box('関西サーフ日誌', '日誌をもっと見る →');
    picked.forEach(function (p) { b.list.appendChild(item(p[0], p[1], true)); });
    if (footer) {
      atBottom(b.root, footer);
    } else {
      grid.parentNode.insertBefore(b.root, grid.nextSibling);
    }
  }

  function atBottom(root, footer) {
    var section = el('section', 'section');
    section.setAttribute('data-ks-daily-bottom', '1');
    section.style.cssText = 'padding-top:36px;padding-bottom:12px;max-width:1100px;margin:0 auto;';
    section.appendChild(root);
    footer.parentNode.insertBefore(section, footer);
  }

  function renderSpot(index, spot) {
    var found = null;
    index.days.some(function (day) {
      var hit = entries(day).filter(function (e) {
        return Array.isArray(e.spots) && e.spots.indexOf(spot) !== -1;
      })[0];
      if (hit) found = [day, hit];
      return !!hit;
    });
    if (!found) return;
    var b = box(SPOTS[spot] + 'の関西サーフ日誌', '日誌をもっと見る →');
    b.list.appendChild(item(found[0], found[1], true));
    var grid = GRIDS[spot] && document.getElementById(GRIDS[spot]);
    if (grid && grid.parentNode) {
      b.root.style.marginTop = '28px';
      grid.parentNode.insertBefore(b.root, grid.nextSibling);
      return;
    }
    var footer = document.querySelector('body > footer');
    if (footer) atBottom(b.root, footer);
  }

  var spot = null;
  if (mode.indexOf('spot:') === 0) {
    spot = mode.slice(5);
    if (!Object.prototype.hasOwnProperty.call(SPOTS, spot)) return;
  } else if (mode !== 'blog') {
    return;
  }
  if (document.querySelector('[data-ks-daily-box]')) return;
  fetch('/daily/index.json?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit' })
    .then(function (res) { if (!res.ok) throw new Error('no index'); return res.json(); })
    .then(function (index) {
      if (!index || index.schema !== 'ks-daily-index-v1' || !Array.isArray(index.days)) return;
      if (spot) renderSpot(index, spot); else renderBlog(index);
    })
    .catch(function () { /* 日誌枠だけを省く */ });
})();

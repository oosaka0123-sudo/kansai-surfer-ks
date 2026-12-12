'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { patch: addNotice } = require('./patch-home-blog-maintenance-note.cjs');
const { patch, link, notice } = require('./patch-home-daily-blog-link.cjs');

const base = '<section class="main-forecast-section">\n  <h2>\n    今日の波と明日の予想\n  </h2>\n  <div id="forecastTwoCards"></div>\n</section>';

test('replaces only the maintenance notice with the daily blog link', () => {
  const live = addNotice(base);
  const out = patch(live);
  assert.ok(out.includes(link));
  assert.ok(out.includes('href="/daily/"'));
  assert.ok(!out.includes('blogMaintenanceNotice'));
  assert.equal(out.replace(link, notice), live);
});

test('is idempotent once the link is in place', () => {
  const once = patch(addNotice(base));
  assert.equal(patch(once), once);
});

test('refuses a page without the exact notice', () => {
  assert.throws(() => patch(base));
  assert.throws(() => patch(addNotice(base).replace('記事の更新が遅れる', '記事が遅れる')));
});

'use strict';
// Replace the homepage "ブログ記事のシステムメンテナンス中" notice (added by #273)
// with a link to the daily blog at /daily/. Nothing else on the page changes.

const assert = require('node:assert/strict');
const fs = require('node:fs');
const { notice } = require('./patch-home-blog-maintenance-note.cjs');

const link = '  <p id="dailyBlogLink" class="meta" style="margin:0 0 1rem;color:var(--cream-soft);">'
  + '<a href="/daily/" style="color:var(--coral-soft);font-weight:700;text-decoration:none;">'
  + '<i class="fa-solid fa-pen-nib" aria-hidden="true"></i> 関西サーフ日誌：今朝の記事を読む</a><br>'
  + '9地点の波のサイズと順位を、毎朝まとめています。</p>';

function patch(html) {
  if (html.includes('id="dailyBlogLink"')) {
    assert.ok(!html.includes('id="blogMaintenanceNotice"'), 'Both notice and link present');
    assert.equal(html.split('id="dailyBlogLink"').length, 2, 'Duplicate link');
    return html;
  }
  assert.equal(html.split(notice).length, 2, 'Expected exactly one maintenance notice');
  assert.equal(html.split('id="blogMaintenanceNotice"').length, 2, 'Unexpected notice markup');
  const out = html.replace(notice, () => link);
  assert.ok(!out.includes('ブログ記事のシステムメンテナンス中'));
  assert.equal(out.replace(link, () => notice), html);
  return out;
}

if (require.main === module) {
  assert.equal(process.argv.length, 4, 'Usage: node scripts/patch-home-daily-blog-link.cjs BEFORE AFTER');
  const raw = fs.readFileSync(process.argv[2]);
  const original = raw.toString('utf8');
  assert.deepEqual(Buffer.from(original), raw, 'Expected UTF-8 input');
  fs.writeFileSync(process.argv[3], patch(original), { flag: 'wx' });
}

module.exports = { patch, link, notice };

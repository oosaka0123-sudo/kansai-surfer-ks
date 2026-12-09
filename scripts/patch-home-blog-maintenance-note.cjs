'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');

const anchor = '    今日の波と明日の予想\n  </h2>';
const notice = '  <p id="blogMaintenanceNotice" class="meta" style="margin:0 0 1rem;color:var(--cream-soft);">'
  + '<strong>ブログ記事のシステムメンテナンス中</strong><br>'
  + '記事の更新が遅れる場合があります。最新の波・風は、各ポイントの波情報ページでご確認ください。</p>';

function patch(html) {
  assert.equal(html.split(anchor).length, 2, 'Expected exactly one forecast heading');
  const section = html.indexOf('<section class="main-forecast-section">');
  const heading = html.indexOf(anchor);
  const cards = html.indexOf('id="forecastTwoCards"');
  assert.ok(section >= 0 && section < heading && heading < cards
    && html.indexOf('</section>', section) > cards, 'Forecast section changed');
  if (html.includes(anchor + '\n' + notice)) {
    assert.equal(html.split('id="blogMaintenanceNotice"').length, 2, 'Duplicate notice');
    return html;
  }
  assert.ok(!html.includes('id="blogMaintenanceNotice"'), 'Unexpected existing notice');
  return html.replace(anchor, () => anchor + '\n' + notice);
}

if (require.main === module) {
  assert.equal(process.argv.length, 4, 'Usage: node scripts/patch-home-blog-maintenance-note.cjs BEFORE AFTER');
  const raw = fs.readFileSync(process.argv[2]);
  const original = raw.toString('utf8');
  assert.deepEqual(Buffer.from(original), raw, 'Expected UTF-8 input');
  fs.writeFileSync(process.argv[3], patch(original), { flag: 'wx' });
}

module.exports = { patch, anchor, notice };

'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function patch(html) {
  assert.ok(!html.includes('id="gptTodayCard"'), 'GPT card already present');
  const replaceOnce = (oldText, newText) => {
    assert.equal(html.split(oldText).length, 2, 'Unexpected homepage layout or article loader');
    html = html.replace(oldText, () => newText);
  };
  const tomorrow = '    <div class="forecast-card-wrap" id="tomorrowCard">';
  replaceOnce(tomorrow, '    <div class="forecast-card-wrap" id="gptTodayCard" hidden></div>\n' + tomorrow);
  const today = "    const todayArticle = selectIssue('today', dayAt(0));";
  replaceOnce(today, today + String.raw`
    const gptMorningSlug = /^\d{4}-\d{2}-\d{2}-gpt-wave-brief$/;
    const gptTodayArticle = published.find(a =>
      a.status === 'published' && a.slug === dayAt(0) + '-gpt-wave-brief' &&
      String(a.date || '').replace(/\./g, '-') === dayAt(0)
    );`);
  const gate = "todayArticle ? '今日の波情報｜毎朝7:00更新' : '今日の波情報'";
  replaceOnce(gate, "todayArticle ? (gptTodayArticle ? '今日の波情報｜Claude版' : '今日の波情報｜毎朝7:00更新') : '今日の波情報'");
  const tomorrowWrap = "    const tomorrowWrap = document.getElementById('tomorrowCard');\n    if (tomorrowWrap)";
  replaceOnce(tomorrowWrap, "    const gptWrap = document.getElementById('gptTodayCard');\n"
    + "    if (gptWrap && gptTodayArticle) {\n"
    + "      gptWrap.innerHTML = buildForecastCard(gptTodayArticle, '今日の波情報｜GPT版', '', '');\n"
    + "      gptWrap.hidden = false;\n"
    + "    }\n\n" + tomorrowWrap);
  const grid = '      const recent = published\n';
  replaceOnce(grid, grid + "        .filter(a => !gptMorningSlug.test(a.slug || ''))\n");
  const loaders = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
    .filter(([, code]) => code.includes('async function loadArticles()'));
  assert.equal(loaders.length, 1);
  new vm.Script(loaders[0][1]);
  return html;
}

if (require.main === module) {
  assert.equal(process.argv.length, 4, 'Usage: node scripts/patch-home-dual-morning.cjs ORIGINAL.html CANDIDATE.html');
  fs.writeFileSync(process.argv[3], patch(fs.readFileSync(process.argv[2], 'utf8')), { flag: 'wx' });
}

module.exports = { patch };

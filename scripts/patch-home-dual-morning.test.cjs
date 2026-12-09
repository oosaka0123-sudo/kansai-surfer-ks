'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { patch } = require('./patch-home-dual-morning.cjs');

test('real homepage: only a published same-JST-day GPT article appears beside Claude', { skip: !process.env.KS_HOME_FIXTURE }, async () => {
  const original = fs.readFileSync(process.env.KS_HOME_FIXTURE, 'utf8');
  const candidate = patch(original);
  assert.ok(candidate.indexOf('id="todayCard"') < candidate.indexOf('id="gptTodayCard"'));
  assert.ok(candidate.indexOf('id="gptTodayCard"') < candidate.indexOf('id="tomorrowCard"'));
  const start = candidate.indexOf('(async function loadArticles()');
  const end = candidate.indexOf('})();', start) + 5;
  const gpt = { slug: '2026-12-10-gpt-wave-brief', date: '2026.12.10', status: 'published' };
  const today = { slug: '2026-12-10-wave-today-20261210', date: '2026.12.10' };
  const tomorrow = { slug: '2026-12-10-wave-forecast-20261211', date: '2026.12.10' };
  const manual = { slug: 'manual' };
  class Fixed extends Date { static now() { return Date.parse('2026-12-09T22:30:00Z'); } }
  const run = async articles => {
    const cards = { todayCard: {}, tomorrowCard: {}, gptTodayCard: { hidden: true }, blogCardGrid: {} };
    await vm.runInNewContext(candidate.slice(start, end), {
      Date: Fixed,
      fetch: async () => ({ json: async () => [...articles, today, tomorrow, manual] }),
      document: { getElementById: id => cards[id] },
      buildForecastCard: (a, label) => [a?.slug, label].join(' / '),
      buildBlogCard: a => a.slug,
    });
    assert.equal(cards.tomorrowCard.innerHTML, tomorrow.slug + ' / 明日の予想｜毎日17:00更新');
    assert.equal(cards.blogCardGrid.innerHTML, manual.slug);
    return cards;
  };
  const dual = await run([gpt]);
  assert.equal(dual.todayCard.innerHTML, today.slug + ' / 今日の波情報｜Claude版');
  assert.equal(dual.gptTodayCard.innerHTML, gpt.slug + ' / 今日の波情報｜GPT版');
  assert.equal(dual.gptTodayCard.hidden, false);
  for (const articles of [[], [{ ...gpt, status: 'draft' }], [{ ...gpt, status: undefined }],
    [{ ...gpt, date: '2026.12.09' }], [{ ...gpt, slug: '2026-12-09-gpt-wave-brief', date: '2026.12.09' }]]) {
    const fallback = await run(articles);
    assert.equal(fallback.gptTodayCard.hidden, true);
    assert.equal(fallback.todayCard.innerHTML, today.slug + ' / 今日の波情報｜毎朝7:00更新');
  }
});

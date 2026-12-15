'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { patch } = require('./patch-home-latest-articles.cjs');

const before = [
  '<script>',
  'async function loadArticles() {}',
  "const grid = document.getElementById('blogCardGrid');",
  '    if (grid) {',
  '      const recent = published',
  '        .filter(a =>',
  "          !/wave-today|wave-forecast/.test(a.slug || '') &&",
  "          !/波予報|波情報|波予想|今日の波|明日の/.test((a.category || '') + (a.title || ''))",
  '        )',
  '        .slice(0, 4);',
  '      grid.cards = recent;',
  '    }',
  '</script>',
].join('\n');

test('only dated automatic issues are excluded before the four-card limit', () => {
  const daily = [
    '2026-12-10-wave-today-20261210', '2026-12-10-wave-forecast-20261211',
    '2026-05-26-151924-wave-forecast-20260527', '2026-12-08-wave-today',
  ].map(slug => ({ slug }));
  const manual = [
    { slug: 'guide-wave-forecast-glossary', title: '今日の波を読む' },
    { slug: 'interview', category: '波情報' },
    { slug: 'news', title: '明日のイベント' },
    { slug: 'manual-four' }, { slug: 'manual-five' },
  ];
  const grid = {};
  const output = patch(before);
  vm.runInNewContext(output.split('\n').slice(1, -1).join('\n'), {
    published: [daily[0], manual[0], ...daily.slice(1), ...manual.slice(1)],
    document: { getElementById: () => grid },
  });
  assert.deepEqual(Array.from(grid.cards), manual.slice(0, 4));
  assert.equal(patch(output), output);
});

test('fails closed if the production filter is not the one reviewed', () => {
  assert.throws(() => patch(before.replace('.filter(a =>', '.filter(a => true &&')));
});

if (process.env.KS_HOME_FIXTURE && process.env.KS_ARTICLES_FIXTURE) {
  test('actual homepage populates today and tomorrow unchanged and filters the latest grid', async () => {
    const original = fs.readFileSync(process.env.KS_HOME_FIXTURE, 'utf8');
    const articles = JSON.parse(fs.readFileSync(process.env.KS_ARTICLES_FIXTURE, 'utf8'));
    const fixture = { slug: '2026-12-10-wave-forecast-20261211', title: 'Test evening forecast',
      date: '2026.12.10', status: 'published' };
    const render = async html => {
      const cards = { todayCard: {}, tomorrowCard: {}, blogCardGrid: {} };
      const start = html.indexOf('(async function loadArticles()');
      const end = html.indexOf('})();', start) + 5;
      class Fixed extends Date { static now() { return Date.parse('2026-12-10T10:00:00Z'); } }
      await vm.runInNewContext(html.slice(start, end), {
        Date: Fixed,
        fetch: async () => ({ json: async () => [fixture, ...articles] }),
        document: { getElementById: id => cards[id] },
        buildForecastCard: a => a?.slug,
        buildBlogCard: a => a.slug,
      });
      return cards;
    };
    const originalCards = await render(original);
    const updatedCards = await render(patch(original));
    assert.equal(originalCards.todayCard.innerHTML, '2026-12-10-wave-today-20261210');
    assert.equal(originalCards.tomorrowCard.innerHTML, fixture.slug);
    assert.deepEqual(updatedCards.todayCard, originalCards.todayCard);
    assert.deepEqual(updatedCards.tomorrowCard, originalCards.tomorrowCard);
    const entries = articles.filter(a => (a.status || 'published') === 'published' &&
      !/^\d{4}-\d{2}-\d{2}(?:-\d{6})?-wave-(?:today|forecast)(?:-\d{8})?$/.test(a.slug || '')).slice(0, 4);
    assert.equal(entries.length, 4);
    assert.equal(updatedCards.blogCardGrid.innerHTML, entries.map(a => a.slug).join(''));
  });
}

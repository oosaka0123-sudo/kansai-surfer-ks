#!/usr/bin/env node
'use strict';
// Patch only the two forecast cards' article selection in an existing production snapshot.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const next = String.raw`    // Never show an old issue as today's forecast or a morning issue as tomorrow's.
    const dayAt = (offset) => new Date(Date.now() + (9 + 24 * offset) * 3600000).toISOString().slice(0, 10);
    const selectIssue = (kind, target) => {
      return published.find(a => {
        const slug = String(a.slug || '');
        const title = String(a.title || '').trim();
        const liveDate = String(a.date || '').replace(/\./g, '-');
        const dated = slug.match(/^(\d{4}-\d{2}-\d{2})-wave-(today|forecast)(?:-(\d{4})(\d{2})(\d{2}))?$/);
        if (!dated || liveDate !== dated[1]) return false;
        const targetDate = dated[3] ? [dated[3], dated[4], dated[5]].join('-') : dated[1];
        if (targetDate !== target) return false;
        // One published morning issue used a forecast slug. Do not infer an issue's
        // slot from its headline: a legitimate evening issue can say "朝の波情報".
        const legacyMorning = slug === '2026-12-05-wave-forecast-20261206' &&
          title === '12月6日（日）朝の波情報｜関西サーファーKS';
        if (kind === 'today') return (dated[2] === 'today' && dated[1] === target) || legacyMorning;
        return dated[2] === 'forecast' && dated[1] === dayAt(0) && !legacyMorning;
      }) || null;
    };
    const todayArticle = selectIssue('today', dayAt(0));
    const tomorrowArticle = selectIssue('tomorrow', dayAt(1));`;
const replacement = next;
// The function text above is embedded in the article-loading script, not the wave scoring script.
const start = /^    \/\/ 今日の波：slugが wave-today の記事だけを対象にする\r?$/gm;
const stop = /^    const todayWrap = document.getElementById\('todayCard'\);\r?$/gm;

function patch(html) {
  const starts = [...html.matchAll(start)];
  if (starts.length !== 1) throw new Error('Missing or ambiguous article selector');
  const begin = starts[0].index;
  const stops = [...html.matchAll(stop)].filter(m => m.index > begin);
  if (!stops.length) throw new Error('Missing card anchor');
  const end = stops[0].index;
  const prior = html.slice(begin, end);
  if (!prior.includes('const todayArticle = published.find(') ||
      !prior.includes('const tomorrowArticle = published.find(') ||
      prior.split(/\r?\n/).length > 18) throw new Error('Unexpected existing selector');
  const eol = prior.includes('\r\n') ? '\r\n' : '\n';
  let output = html.slice(0, begin) + replacement.replace(/\n/g, eol) + eol + eol + html.slice(end);
  // Missing issues use plain, non-clickable copy, without promising a daily publishing time.
  for (const [variable, label, title, desc, newLabel, newTitle, newDesc] of [
    ['todayArticle','今日の波情報｜毎朝7:00更新','今日の波情報','今朝の各スポット波状況をまとめています。','今日の波情報','今日の記事はまだありません','各ポイントの波情報はページ上部から確認できます。'],
    ['tomorrowArticle','明日の予想｜毎日17:00更新','明日の波予想','明日の波予想をチェック。週末・遠征前の参考にどうぞ。','明日の予想','明日の記事はまだありません','公開されたら、この枠に表示します。'],
  ]) {
    const before = [variable, label, title, desc].map((v,i)=>i ? "'" + v + "'" : v).join(', ');
    const after = [variable, variable + " ? '" + label + "' : '" + newLabel + "'", "'" + newTitle + "'", "'" + newDesc + "'"].join(', ');
    if (output.split(before).length !== 2) throw new Error('Unexpected article card labels: ' + variable);
    output = output.replace(before, after);
  }
  const blocks = [...output.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
    .filter(m => m[1].includes('async function loadArticles()'));
  assert.equal(blocks.length, 1);
  new vm.Script(blocks[0][1]);
  return output;
}
function selfTest() {
  const a = (slug, title, date) => ({slug, title, date});
  const morning = a('2026-12-05-wave-forecast-20261206', '12月6日（日）朝の波情報｜関西サーファーKS', '2026.12.05');
  const evening = a('2026-12-06-wave-forecast-20261207', '12月7日（月）朝の波情報｜関西', '2026.12.06');
  const stale = a('2026-11-28-wave-today', '古い朝刊', '2026.11.28');
  const native = a('2026-12-07-wave-today', '今日の波情報', '2026.12.07');
  const run = (published, now = '2026-12-06T14:59:00Z') => {
    class Fixed extends Date { static now() { return Date.parse(now); } }
    return vm.runInNewContext(replacement + '\n[todayArticle, tomorrowArticle]', {Date:Fixed,published});
  };
  assert.equal(run([stale, morning, evening])[0], morning);
  assert.equal(run([stale, morning, evening])[1], evening);
  assert.equal(run([stale, morning], '2026-12-05T14:59:00Z')[1], null);
  assert.equal(run([stale, evening], '2026-12-06T15:00:00Z')[0], null);
  assert.equal(run([stale, evening], '2026-12-06T15:00:00Z')[1], null);
  assert.equal(run([evening, native], '2026-12-06T15:00:00Z')[0], native);
  assert.equal(run([{...evening,date:'2026.12.05'}])[1], null);
}
selfTest();
if (process.argv.length === 4) {
  const input = fs.readFileSync(process.argv[2], 'utf8');
  fs.writeFileSync(process.argv[3], patch(input));
  console.log('Article selector tests passed; live snapshot parsed after scoped patch.');
} else if (process.argv.length !== 2) {
  throw new Error('usage: patch-home-forecast-article-slots.cjs [before.html after.html]');
}

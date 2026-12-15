'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const before = [
  '        .filter(a =>',
  "          !/wave-today|wave-forecast/.test(a.slug || '') &&",
  "          !/波予報|波情報|波予想|今日の波|明日の/.test((a.category || '') + (a.title || ''))",
  '        )',
].join('\n');
const after = String.raw`        .filter(a => !/^\d{4}-\d{2}-\d{2}(?:-\d{6})?-wave-(?:today|forecast)(?:-\d{8})?$/.test(a.slug || ''))`;

function patch(html) {
  const start = html.indexOf('    const recent = published');
  assert.ok(start >= 0, 'Missing latest-articles filter');
  const end = html.indexOf('        .slice(0, 4);', start);
  assert.ok(end > start, 'Missing latest-articles limit');
  const block = html.slice(start, end);
  assert.ok(html.slice(0, start).endsWith("const grid = document.getElementById('blogCardGrid');\n    if (grid) {\n  "), 'Wrong article section');
  if (block.includes(after) && !block.includes(before)) return html;
  assert.equal(block.split(before).length, 2, 'Unexpected latest-articles filter');
  const output = html.slice(0, start) + block.replace(before, after) + html.slice(end);
  const scripts = [...output.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
    .filter(([, js]) => js.includes('async function loadArticles()'));
  assert.equal(scripts.length, 1);
  new vm.Script(scripts[0][1]);
  return output;
}

if (require.main === module) {
  assert.equal(process.argv.length, 4, 'Usage: node scripts/patch-home-latest-articles.cjs ORIGINAL.html CANDIDATE.html');
  const original = fs.readFileSync(process.argv[2]);
  const html = original.toString('utf8');
  assert.deepEqual(Buffer.from(html), original, 'Expected UTF-8');
  fs.writeFileSync(process.argv[3], patch(html), { flag: 'wx' });
}

module.exports = { patch };

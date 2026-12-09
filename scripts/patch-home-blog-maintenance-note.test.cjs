'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { patch, anchor, notice } = require('./patch-home-blog-maintenance-note.cjs');

const before = '<section class="main-forecast-section">\n  <h2>\n' + anchor
  + '\n  <div id="forecastTwoCards"></div>\n</section>';

test('only inserts a note directly after the forecast h2', () => {
  const after = patch(before);
  assert.equal(after, before.replace(anchor, anchor + '\n' + notice));
  assert.equal(patch(after), after);
});
test('stops for a changed section or duplicated heading', () => {
  assert.throws(() => patch(before.replace('forecastTwoCards', 'different')));
  assert.throws(() => patch(before + before));
});
test('exactly one insertion on the current homepage copy', { skip: !process.env.KS_HOME_FIXTURE }, () => {
  const original = fs.readFileSync(process.env.KS_HOME_FIXTURE, 'utf8');
  const after = patch(original);
  assert.equal(after.replace('\n' + notice, ''), original);
  assert.ok(after.includes(anchor + '\n' + notice));
});

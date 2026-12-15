'use strict';

const ACCOUNT = 'kansaisurfer.ks';
const MAX_CACHE_AGE_MS = 24 * 60 * 60 * 1000;
const ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:?\d{2})$/;
const POST = /^https:\/\/(?:www\.)?instagram\.com\/(p|reel)\/([A-Za-z0-9_-]{5,32})\/?$/;

function time(value) {
  return typeof value === 'string' && ISO.test(value) ? Date.parse(value) : NaN;
}

// Supply the verified account identity and its media from the official Meta API.
// Never print the upstream payload or include the access token in the public result.
function selectLatest(username, media, now = new Date()) {
  if (username !== ACCOUNT || !Array.isArray(media) || !media.length ||
      media.length > 100 || !Number.isFinite(+now)) return null;
  let latest = null;
  for (const row of media) {
    const published = time(row?.timestamp);
    const match = typeof row?.permalink === 'string' ? POST.exec(row.permalink) : null;
    if (!match || !Number.isFinite(published) || published > +now) return null;
    const permalink = 'https://www.instagram.com/' + match[1] + '/' + match[2] + '/';
    if (!latest || published > latest.published) {
      latest = { published, permalink, ambiguous: false };
    } else if (published === latest.published && permalink !== latest.permalink) {
      latest.ambiguous = true;
    }
  }
  if (latest.ambiguous) return null;
  return {
    account: ACCOUNT, permalink: latest.permalink,
    published_at: new Date(latest.published).toISOString().replace('.000Z','Z'),
    checked_at: now.toISOString().replace(/\.\d{3}Z$/,'Z'),
  };
}

// A verified older post may still be the newest; expire the verification, not the post.
function currentPermalink(cache, now = new Date()) {
  if (!cache || cache.account !== ACCOUNT || typeof cache.permalink !== 'string' ||
      !POST.test(cache.permalink) || !Number.isFinite(+now)) return null;
  const checked = time(cache.checked_at), published = time(cache.published_at);
  if (!Number.isFinite(checked) || !Number.isFinite(published) || published > checked ||
      +now < checked || +now - checked >= MAX_CACHE_AGE_MS) return null;
  return cache.permalink;
}

module.exports = { selectLatest, currentPermalink };

if (process.argv.includes('--self-test')) {
  const assert = require('node:assert/strict');
  const now = new Date('2026-12-12T00:00:00Z');
  const pinned = { timestamp: '2026-12-01T08:00:00Z', permalink: 'https://www.instagram.com/p/Abcd1234/' };
  const recent = { timestamp: '2026-12-11T20:00:00+0900', permalink: 'https://www.instagram.com/reel/FGH56789/' };
  const result = selectLatest(ACCOUNT, [pinned, recent], now);
  assert.equal(result.permalink, recent.permalink);
  assert.deepEqual(selectLatest(ACCOUNT, [recent, pinned], now), result);
  assert.equal(selectLatest('another-account', [recent], now), null);
  assert.equal(selectLatest(ACCOUNT, [], now), null);
  assert.equal(selectLatest(ACCOUNT, [pinned, {...recent, permalink:'https://www.instagram.com.evil.invalid/reel/FGH56789/'}], now), null);
  assert.equal(selectLatest(ACCOUNT, [pinned, {...recent, timestamp:'2026-12-13T00:00:00Z'}], now), null);
  assert.equal(selectLatest(ACCOUNT, [recent, {...recent, permalink:pinned.permalink}], now), null);
  assert.equal(currentPermalink(result, now), recent.permalink);
  assert.equal(currentPermalink(result, new Date('2026-12-13T00:00:00Z')), null);
  assert.equal(currentPermalink({...result, account:'wrong'}, now), null);
  assert.equal(currentPermalink(selectLatest(ACCOUNT, [pinned], now), now), pinned.permalink);
  console.log('PASS: 11 assertions for newest media, account, URL, timestamp and cache freshness');
}

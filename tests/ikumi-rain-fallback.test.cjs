const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const adapterSrc = fs.readFileSync('ikumi-hourly/adapter.js', 'utf8');
const embedHtml = fs.readFileSync('ikumi-hourly/index.html', 'utf8');
const ikumiHtml = fs.readFileSync('ikumi.html', 'utf8');
const tide2026 = JSON.parse(fs.readFileSync('ikumi-hourly/data/L7-2026.json', 'utf8'));

const NOW = Date.parse('2026-12-22T16:10:00+09:00');
const DateMock = class extends Date {
  constructor(...args) { super(...(args.length ? args : [NOW])); }
  static now() { return NOW; }
};

function makeTimes(days = 4) {
  const start = Date.parse('2026-12-22T00:00:00Z');
  return Array.from({ length: days * 24 }, (_, i) =>
    new Date(start + i * 3600000).toISOString().slice(0, 16)
  );
}

function makeModel() {
  const time = makeTimes(4);
  return {
    spot: 'ikumi',
    updated_at: '2026-12-22 16:05:00',
    marine: {
      hourly: {
        time,
        wave_height: time.map(() => 1.1),
        wave_period: time.map(() => 8.5),
      },
    },
    weather: {
      hourly: {
        time,
        wind_speed_10m: time.map(() => 4.2),
        wind_direction_10m: time.map(() => 315),
        weather_code: time.map(() => 2),
        temperature_2m: time.map(() => 13.5),
      },
    },
  };
}

function makeRainPayload() {
  const time = makeTimes(4);
  const precipitation = time.map((t) => {
    if (t === '2026-12-22T12:00') return null;
    if (t === '2026-12-23T17:00') return 2.4;
    if (t === '2026-12-23T18:00') return 1.6;
    return 0;
  });
  const precipitation_probability = time.map((t) => {
    if (t === '2026-12-22T12:00') return null;
    if (t === '2026-12-23T17:00') return 85;
    if (t === '2026-12-23T18:00') return 70;
    return 10;
  });
  return {
    latitude: 33.5,
    longitude: 134.3125,
    timezone: 'Asia/Tokyo',
    utc_offset_seconds: 32400,
    hourly: { time, precipitation, precipitation_probability },
  };
}

async function runAdapter(fetchImpl) {
  const state = {};
  const win = {};
  const root = { querySelector: () => state };
  const requests = [];
  const fetch = async (url, init) => {
    requests.push(url);
    if (url.includes('spot_ikumi.json')) {
      return { ok: true, status: 200, json: async () => makeModel() };
    }
    if (url.includes('L7-2026.json')) {
      return { ok: true, status: 200, json: async () => tide2026 };
    }
    return fetchImpl(url, init);
  };
  await vm.runInNewContext(adapterSrc, {
    Date: DateMock,
    document: {
      querySelector: (q) => (q === '[data-forecast]' ? root : {}),
      createElement: () => ({}),
      body: { appendChild: () => {} },
    },
    window: win,
    AbortController,
    URLSearchParams,
    setTimeout,
    clearTimeout,
    console: { warn() {} },
    fetch,
  });
  return { data: win.KANTO_FORECAST_DATA, requests };
}

test('normal direct Open-Meteo success does not call rain.php and preserves nulls', async () => {
  const { data, requests } = await runAdapter(async (url) => {
    if (url.startsWith('https://api.open-meteo.com/')) {
      return { ok: true, status: 200, json: async () => makeRainPayload() };
    }
    throw new Error('Unexpected fetch: ' + url);
  });
  assert.equal(requests.some((u) => u.includes('rain.php')), false);
  assert.equal(data.status, 'model_only');
  assert.equal(data.tide.days.length, 365);
  const missingSlot = data.hourly.find((h) => h.time === '2026-12-22T12:00:00+09:00');
  const rainSlot = data.hourly.find((h) => h.time === '2026-12-23T17:00:00+09:00');
  const zeroSlot = data.hourly.find((h) => h.time === '2026-12-22T15:00:00+09:00');
  assert.equal(missingSlot.precipitation_1h_mm, null);
  assert.equal(missingSlot.precipitation_probability_pct, null);
  assert.equal(rainSlot.precipitation_1h_mm, 2.4);
  assert.equal(rainSlot.precipitation_probability_pct, 85);
  assert.equal(zeroSlot.precipitation_1h_mm, 0);
  assert.equal(rainSlot.wave_height_m, 1.1);
  assert.equal(rainSlot.wind_speed_ms, 4.2);
});

test('external Open-Meteo network block falls back to same-origin rain.php', async () => {
  const { data, requests } = await runAdapter(async (url) => {
    if (url.startsWith('https://api.open-meteo.com/')) {
      throw new TypeError('Failed to fetch');
    }
    if (url.startsWith('./rain.php?')) {
      return { ok: true, status: 200, json: async () => makeRainPayload() };
    }
    throw new Error('Unexpected fetch: ' + url);
  });
  assert.equal(requests.filter((u) => u.startsWith('https://api.open-meteo.com/')).length, 1);
  assert.equal(requests.filter((u) => u.startsWith('./rain.php?')).length, 1);
  const missingSlot = data.hourly.find((h) => h.time === '2026-12-22T12:00:00+09:00');
  const rainSlot = data.hourly.find((h) => h.time === '2026-12-23T17:00:00+09:00');
  assert.equal(missingSlot.precipitation_1h_mm, null);
  assert.equal(missingSlot.precipitation_probability_pct, null);
  assert.equal(rainSlot.precipitation_1h_mm, 2.4);
  assert.equal(rainSlot.precipitation_probability_pct, 85);
  assert.equal(data.status, 'model_only');
  assert.equal(data.tide.days.length, 365);
});

test('external Open-Meteo HTTP 429 falls back to same-origin rain.php', async () => {
  const { data, requests } = await runAdapter(async (url) => {
    if (url.startsWith('https://api.open-meteo.com/')) {
      return { ok: false, status: 429, json: async () => ({ error: true, reason: 'rate limit' }) };
    }
    if (url.startsWith('./rain.php?')) {
      return { ok: true, status: 200, json: async () => makeRainPayload() };
    }
    throw new Error('Unexpected fetch: ' + url);
  });
  assert.equal(requests.filter((u) => u.startsWith('./rain.php?')).length, 1);
  const rainSlot = data.hourly.find((h) => h.time === '2026-12-23T17:00:00+09:00');
  assert.equal(rainSlot.precipitation_1h_mm, 2.4);
  assert.equal(rainSlot.precipitation_probability_pct, 85);
});

test('both direct Open-Meteo and rain.php 503 leave all rain values null without breaking wave/wind/tide', async () => {
  const { data, requests } = await runAdapter(async (url) => {
    if (url.startsWith('https://api.open-meteo.com/')) {
      throw new TypeError('Failed to fetch');
    }
    if (url.startsWith('./rain.php?')) {
      return { ok: false, status: 503, json: async () => ({ error: 'rain_unavailable' }) };
    }
    throw new Error('Unexpected fetch: ' + url);
  });
  assert.equal(requests.filter((u) => u.startsWith('./rain.php?')).length, 1);
  assert.equal(data.status, 'model_only');
  assert.equal(data.tide.days.length, 365);
  assert.ok(data.hourly.every((h) => h.precipitation_1h_mm === null && h.precipitation_probability_pct === null));
  assert.ok(data.hourly.every((h) => h.wave_height_m === 1.1 && h.wind_speed_ms === 4.2));
});

test('out-of-range coordinates on direct response trigger fallback and out-of-range values become null', async () => {
  const badDirect = makeRainPayload();
  badDirect.latitude = 35.0;
  const fallbackWithBadVal = makeRainPayload();
  fallbackWithBadVal.hourly.precipitation[10] = -1.5;
  fallbackWithBadVal.hourly.precipitation_probability[10] = 120;
  const { data, requests } = await runAdapter(async (url) => {
    if (url.startsWith('https://api.open-meteo.com/')) {
      return { ok: true, status: 200, json: async () => badDirect };
    }
    if (url.startsWith('./rain.php?')) {
      return { ok: true, status: 200, json: async () => fallbackWithBadVal };
    }
    throw new Error('Unexpected fetch: ' + url);
  });
  assert.equal(requests.filter((u) => u.startsWith('./rain.php?')).length, 1);
  const badSlot = data.hourly.find((h) => h.time === '2026-12-22T10:00:00+09:00');
  assert.equal(badSlot.precipitation_1h_mm, null);
  assert.equal(badSlot.precipitation_probability_pct, null);
});

test('cache busting updated for ikumi embed and adapter only', () => {
  assert.ok(embedHtml.includes('src="./adapter.js?v=20261222-rain"'));
  assert.ok(ikumiHtml.includes('href="ikumi-hourly/index.html?v=20261222-rain"'));
  assert.ok(ikumiHtml.includes('src="ikumi-hourly/index.html?v=20261222-rain"'));
});

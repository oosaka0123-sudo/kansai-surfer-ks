'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const os = require('node:os');
const { spawn, execFileSync } = require('node:child_process');

const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const FIXED_NOW = Date.parse('2026-12-22T16:10:00+09:00');

function makeTimes(days = 4) {
  const start = Date.parse('2026-12-22T00:00:00Z');
  return Array.from({ length: days * 24 }, (_, i) =>
    new Date(start + i * 3600000).toISOString().slice(0, 16)
  );
}

function makeSpotIkumi() {
  const time = makeTimes(4);
  return {
    spot: 'ikumi',
    name: '生見',
    updated_at: '2026-12-22 16:05:00',
    marine: {
      latitude: 33.458336,
      longitude: 134.37502,
      timezone: 'Asia/Tokyo',
      utc_offset_seconds: 32400,
      hourly: {
        time,
        wave_height: time.map((_, i) => Number((0.9 + (i % 5) * 0.1).toFixed(1))),
        wave_period: time.map(() => 8.5),
        wave_direction: time.map(() => 140),
        swell_wave_height: time.map(() => 0.8),
        swell_wave_period: time.map(() => 8.5),
        swell_wave_direction: time.map(() => 140),
      },
    },
    weather: {
      latitude: 33.5,
      longitude: 134.3125,
      timezone: 'Asia/Tokyo',
      utc_offset_seconds: 32400,
      hourly: {
        time,
        wind_speed_10m: time.map((_, i) => Number((3.0 + (i % 4) * 0.5).toFixed(1))),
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
    if (t === '2026-12-23T08:00') return null; // explicit missing slot must render as "—"
    if (t === '2026-12-23T17:00') return 2.4;
    if (t === '2026-12-23T18:00') return 1.6;
    return 0.0;
  });
  const precipitation_probability = time.map((t) => {
    if (t === '2026-12-23T08:00') return null; // explicit missing slot must render as "—"
    if (t === '2026-12-23T17:00') return 85;
    if (t === '2026-12-23T18:00') return 70;
    return 10;
  });
  return {
    latitude: 33.5,
    longitude: 134.3125,
    utc_offset_seconds: 32400,
    timezone: 'Asia/Tokyo',
    hourly_units: {
      time: 'iso8601',
      precipitation: 'mm',
      precipitation_probability: '%',
    },
    hourly: { time, precipitation, precipitation_probability },
  };
}

function runRainPhpServe(mode, cacheDir) {
  const payload = JSON.stringify(makeRainPayload());
  const code = `
    require ${JSON.stringify(path.resolve('ikumi-hourly/rain.php'))};
    $now = new DateTimeImmutable('2026-12-22T16:10:00+09:00');
    $mode = ${JSON.stringify(mode)};
    $fetcher = $mode === 'ok'
      ? static fn(): string => ${JSON.stringify(payload)}
      : static fn(): ?string => null;
    $res = ks_ikumi_rain_serve($fetcher, ${JSON.stringify(cacheDir)}, $now, 600);
    echo json_encode($res);
  `;
  return JSON.parse(execFileSync('php', ['-r', code], { encoding: 'utf8' }));
}

async function main() {
  const workDir = fs.mkdtempSync(path.join(os.tmpdir(), 'ks-ikumi-browser-'));
  let rainPhpMode = 'ok';
  let rainPhpHits = 0;

  const server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    if (u.pathname === '/data/spot_ikumi.json') {
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify(makeSpotIkumi()));
      return;
    }
    if (u.pathname === '/ikumi-hourly/rain.php') {
      rainPhpHits++;
      const subCache = path.join(workDir, 'cache-' + rainPhpMode);
      fs.mkdirSync(subCache, { recursive: true });
      const served = runRainPhpServe(rainPhpMode, subCache);
      res.writeHead(served.status, {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
      });
      res.end(served.body);
      return;
    }
    const f = path.resolve('.', '.' + u.pathname);
    if (!f.startsWith(process.cwd() + path.sep) || !fs.existsSync(f) || !fs.statSync(f).isFile()) {
      res.writeHead(404);
      res.end();
      return;
    }
    const ct = u.pathname.endsWith('.js')
      ? 'text/javascript; charset=utf-8'
      : u.pathname.endsWith('.css')
        ? 'text/css; charset=utf-8'
        : u.pathname.endsWith('.json')
          ? 'application/json; charset=utf-8'
          : 'text/html; charset=utf-8';
    res.writeHead(200, { 'Content-Type': ct });
    res.end(fs.readFileSync(f));
  });

  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const baseUrl = 'http://127.0.0.1:' + server.address().port;

  let chrome;
  let ws;
  let send;
  try {
    const executable =
      process.env.CHROME ||
      ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium'].find((p) =>
        fs.existsSync(p)
      ) ||
      'google-chrome';

    const profileDir = path.join(workDir, 'chrome');
    fs.mkdirSync(profileDir, { recursive: true });
    let err = '';
    chrome = spawn(
      executable,
      [
        '--headless=new',
        '--no-sandbox',
        '--disable-gpu',
        '--disable-dev-shm-usage',
        '--disable-background-networking',
        '--no-first-run',
        '--remote-debugging-address=127.0.0.1',
        '--remote-debugging-port=0',
        '--user-data-dir=' + profileDir,
        'about:blank',
      ],
      { stdio: ['ignore', 'ignore', 'pipe'] }
    );
    chrome.stderr.on('data', (d) => {
      err = (err + d).slice(-4000);
    });
    const portFile = path.join(profileDir, 'DevToolsActivePort');
    let port;
    for (let i = 0; i < 200; i++) {
      if (fs.existsSync(portFile)) {
        port = fs.readFileSync(portFile, 'utf8').split('\n')[0];
        break;
      }
      if (chrome.exitCode !== null) break;
      await pause(100);
    }
    assert.ok(port, 'Chrome launch failed: ' + err);

    const targets = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json();
    ws = new WebSocket(targets.find((x) => x.type === 'page').webSocketDebuggerUrl);
    await new Promise((r, j) => {
      ws.onopen = r;
      ws.onerror = j;
    });

    let id = 0;
    const pending = new Map();
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id && pending.has(m.id)) {
        const [r, j, t] = pending.get(m.id);
        clearTimeout(t);
        pending.delete(m.id);
        m.error ? j(Error(m.error.message)) : r(m.result);
      }
    };
    send = (method, params = {}) =>
      new Promise((r, j) => {
        const n = ++id;
        const t = setTimeout(() => {
          pending.delete(n);
          j(Error(method + ' timeout'));
        }, 20000);
        pending.set(n, [r, j, t]);
        ws.send(JSON.stringify({ id: n, method, params }));
      });
    const evalJS = async (expression) => {
      const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
      if (r.exceptionDetails) throw Error(r.exceptionDetails.text + ' ' + JSON.stringify(r.exceptionDetails.exception));
      return r.result.value;
    };

    await send('Page.enable');
    await send('Runtime.enable');
    await send('Network.enable');

    let extNetRequests = 0;
    ws.addEventListener('message', (e) => {
      const m = JSON.parse(e.data);
      if (m.method === 'Network.requestWillBeSent' && String(m.params?.request?.url || '').startsWith('https://api.open-meteo.com/')) {
        extNetRequests++;
      }
    });

    const rainPayloadJson = JSON.stringify(makeRainPayload());
    const scenarios = [
      { name: 'normal-direct', extMode: 'ok', phpMode: 'ok', width: 390, expectRain: true, expectPhpHits: 0 },
      { name: 'android-360-ext-blocked', extMode: 'block', phpMode: 'ok', width: 360, expectRain: true, expectPhpHits: 1 },
      { name: 'android-390-ext-429', extMode: '429', phpMode: 'ok', width: 390, expectRain: true, expectPhpHits: 1 },
      { name: 'android-390-all-failed', extMode: 'block', phpMode: '503', width: 390, expectRain: false, expectPhpHits: 1 },
    ];

    for (const sc of scenarios) {
      rainPhpMode = sc.phpMode;
      rainPhpHits = 0;
      extNetRequests = 0;
      await send('Network.setBlockedURLs', {
        urls: sc.extMode === 'block' ? ['*api.open-meteo.com*'] : [],
      });
      await send('Emulation.setDeviceMetricsOverride', {
        width: sc.width,
        height: 844,
        deviceScaleFactor: 2,
        mobile: true,
      });

      const injectSource = `(() => {
        const RealDate = Date;
        class MockDate extends RealDate {
          constructor(...a) { super(...(a.length ? a : [${FIXED_NOW}])); }
          static now() { return ${FIXED_NOW}; }
        }
        window.Date = MockDate;
        const origFetch = window.fetch.bind(window);
        window.__extCalls = 0;
        window.fetch = (input, init) => {
          const url = typeof input === 'string' ? input : input.url;
          if (url.startsWith('https://api.open-meteo.com/')) {
            window.__extCalls++;
            if (${JSON.stringify(sc.extMode)} === 'block') {
              return origFetch(input, init); // blocked natively by CDP Network.setBlockedURLs
            }
            if (${JSON.stringify(sc.extMode)} === '429') {
              return Promise.resolve(new Response(JSON.stringify({ error: true, reason: 'Too Many Requests' }), {
                status: 429,
                headers: { 'Content-Type': 'application/json' },
              }));
            }
            return Promise.resolve(new Response(${JSON.stringify(rainPayloadJson)}, {
              status: 200,
              headers: { 'Content-Type': 'application/json' },
            }));
          }
          return origFetch(input, init);
        };
      })();`;

      const { identifier } = await send('Page.addScriptToEvaluateOnNewDocument', { source: injectSource });
      try {
        await send('Page.navigate', { url: baseUrl + '/ikumi-hourly/index.html?v=20261222-rain&sc=' + sc.name });
        let ready = false;
        for (let i = 0; i < 100; i++) {
          ready = await evalJS(
            "Boolean(window.KANTO_FORECAST_DATA && window.KANTO_FORECAST_DATA.pending_sources.length === 0 && document.querySelector('[data-grid] .cell.value') && document.querySelector('[data-tide-rain-grid] .tide-rain-value'))"
          ).catch(() => false);
          if (ready) break;
          await pause(100);
        }
        assert.ok(ready, sc.name + ': forecast rendered');

        // Switch to "明日" (2026-12-23) where 08:00 is null and 17:00/18:00 have rain
        const res = await evalJS(`(() => {
          document.querySelector('[data-compact-day="1"]').click();
          const info = document.querySelector('[data-rain-info]').textContent.trim();
          const tideInfo = document.querySelector('[data-tide-info]').textContent.trim();
          const stateText = document.querySelector('[data-state]').textContent.trim();
          const rainBars = [...document.querySelectorAll('[data-rain-chart] rect[fill="#479be4"]')].length;
          const cells = [...document.querySelectorAll('[data-tide-rain-grid] .tide-rain-cell')];
          // Rows: 0=時刻, 1=潮位, 2=降水, 3=確率, 4=気温 (each row = 1 label + 17 values = 18 cells)
          const rowVals = (r) => cells.slice(r * 18 + 1, r * 18 + 18).map(el => el.textContent.trim());
          const waveBars = [...document.querySelectorAll('[data-chart] rect[data-wave-value]')].length;
          const windDots = [...document.querySelectorAll('[data-chart] circle[data-wind-value]')].length;
          return {
            info,
            tideInfo,
            stateText,
            rainBars,
            waveBars,
            windDots,
            tideRow: rowVals(1),
            rainRow: rowVals(2),
            probRow: rowVals(3),
            extCalls: window.__extCalls,
            overflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
          };
        })()`);

        assert.equal(res.extCalls, 1, sc.name + ': direct Open-Meteo attempted once');
        if (sc.extMode === 'block') {
          assert.equal(extNetRequests, 1, sc.name + ': real Chrome network request blocked by CDP');
        }
        assert.equal(rainPhpHits, sc.expectPhpHits, sc.name + ': rain.php hit count');
        assert.equal(res.waveBars, 17, sc.name + ': wave bars intact');
        assert.equal(res.windDots, 17, sc.name + ': wind dots intact');
        assert.ok(res.tideRow.every((v) => /^\d+$/.test(v)), sc.name + ': tide cm intact');
        assert.equal(res.overflowX, false, sc.name + ': no horizontal overflow at ' + sc.width + 'px');

        if (sc.expectRain) {
          assert.match(res.info, /取得済み分合計 4\.0mm（16\/17時間）/, sc.name + ': shows exact partial sum without fabricating missing hour');
          assert.equal(res.rainBars, 2, sc.name + ': renders 2 rain bars for 17:00 and 18:00');
          // Index 4 = 08:00 (04 + 4), Index 13 = 17:00 (04 + 13), Index 14 = 18:00
          assert.equal(res.rainRow[4], '—', sc.name + ': missing 08:00 rain stays —, not 0.0');
          assert.equal(res.probRow[4], '—', sc.name + ': missing 08:00 prob stays —, not 0');
          assert.equal(res.rainRow[13], '2.4', sc.name + ': 17:00 rain 2.4mm');
          assert.equal(res.probRow[13], '85', sc.name + ': 17:00 prob 85%');
          assert.equal(res.rainRow[14], '1.6', sc.name + ': 18:00 rain 1.6mm');
          assert.equal(res.probRow[14], '70', sc.name + ': 18:00 prob 70%');
          assert.equal(res.rainRow[0], '0.0', sc.name + ': genuine 0.0mm shown');
        } else {
          assert.equal(res.info, '降水データ未取得', sc.name + ': shows unavailable label');
          assert.equal(res.rainBars, 0, sc.name + ': zero rain bars on full outage');
          assert.ok(res.rainRow.every((v) => v === '—'), sc.name + ': all rain cells stay —');
          assert.ok(res.probRow.every((v) => v === '—'), sc.name + ': all prob cells stay —');
        }

        console.log('BROWSER_PASS', sc.name, JSON.stringify({
          width: sc.width,
          extCalls: res.extCalls,
          rainPhpHits,
          info: res.info,
          rainBars: res.rainBars,
          waveBars: res.waveBars,
          windDots: res.windDots,
        }));
      } finally {
        await send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
      }
    }
  } finally {
    try { await send('Browser.close'); } catch {}
    try { ws?.close(); } catch {}
    if (chrome && chrome.exitCode === null) {
      await new Promise((resolve) => {
        const timer = setTimeout(() => { try { chrome.kill('SIGKILL'); } catch {} resolve(); }, 1500);
        chrome.once('exit', () => { clearTimeout(timer); resolve(); });
        try { chrome.kill(); } catch { clearTimeout(timer); resolve(); }
      });
    }
    server.close();
    await pause(150);
    try { fs.rmSync(workDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); } catch {}
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

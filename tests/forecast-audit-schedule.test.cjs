'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const expected={
 'forecast-audit-capture.yml':['30 10 * * *','7 11 * * *','7 12 * * *'],
 'forecast-audit-wind.yml':['13 2 * * *'],
 'forecast-audit-summary.yml':['17 7 * * *'],
 'forecast-audit-archive.yml':['47 7 * * *']
};
test('audit schedules explicitly use UTC equivalent of fixed JST targets',()=>{for(const [f,cron] of Object.entries(expected)){const s=fs.readFileSync('.github/workflows/'+f,'utf8');assert.deepEqual([...s.matchAll(/^\s+- cron: '([^']+)'$/gm)].map(m=>m[1]),cron,f);assert.ok(!/^\s+timezone:/m.test(s),f)}});
test('scheduled capture and morning retain hard actual-time guards',()=>{const c=fs.readFileSync('.github/workflows/forecast-audit-capture.yml','utf8'),w=fs.readFileSync('.github/workflows/forecast-audit-wind.yml','utf8');assert.match(c,/\-lt 1930/);assert.match(c,/\-gt 2200/);assert.match(w,/\-lt 1100/);assert.match(w,/\-gt 1500/);assert.match(c,/TZ=Asia\/Tokyo/);assert.match(w,/TZ=Asia\/Tokyo/)});

test('capture retains separate actual-time and cron evidence even after guard failure',()=>{const s=fs.readFileSync('.github/workflows/forecast-audit-capture.yml','utf8');assert.match(s,/EVENT_CRON: \$\{\{ github\.event\.schedule \}\}/);for(const k of ['observed_utc','observed_jst','run_id','run_attempt','manual_not_scheduled','outside_evening_window'])assert.ok(s.includes(k),k);assert.match(s,/if: always\(\) && \(steps\.issuance_window\.outcome == 'success' \|\| steps\.issuance_window\.outcome == 'failure'\)/);assert.match(s,/path: audit-window\/report\.json/);assert.ok(s.indexOf('audit-window/report.json')<s.indexOf('exit 1'));assert.match(s,/name: ks-forecast-\$\{\{ github\.event_name \}\}/)});

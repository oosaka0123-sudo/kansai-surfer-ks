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

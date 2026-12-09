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

test('capture retains separate actual-time and cron evidence even when a late run is skipped',()=>{const s=fs.readFileSync('.github/workflows/forecast-audit-capture.yml','utf8');assert.match(s,/EVENT_CRON: \$\{\{ github\.event\.schedule \}\}/);for(const k of ['observed_utc','observed_jst','run_id','run_attempt','manual_not_scheduled','outside_evening_window'])assert.ok(s.includes(k),k);assert.match(s,/if: always\(\) && \(steps\.issuance_window\.outcome == 'success' \|\| steps\.issuance_window\.outcome == 'failure'\)/);assert.match(s,/path: audit-window\/report\.json/);assert.ok(s.indexOf('audit-window/report.json')<s.indexOf('skipped=true'));assert.match(s,/if: steps\.issuance_window\.outputs\.skipped != 'true'/);assert.ok(s.includes('監査未実施'));assert.match(s,/name: ks-forecast-\$\{\{ github\.event_name \}\}/)});

test('actual shell guard records exact boundaries and manual provenance', {skip:process.platform!=='linux'},()=>{
 const {spawnSync}=require('node:child_process'), os=require('node:os'), path=require('node:path');
 const yaml=fs.readFileSync('.github/workflows/forecast-audit-capture.yml','utf8');
 const guard=yaml.split('      - name: Guard scheduled JST issuance window\n')[1].split('      - name: Freeze publicly served KS forecast\n')[0].split('        run: |\n')[1].trimEnd().split('\n').map(l=>l.slice(10)).join('\n');
 const clock='date() { if [ "$*" = "+%s" ]; then printf "%s\\n" "$FIXTURE_EPOCH"; else command date "$@"; fi; }\n';
 for(const [hm,event,status,code] of [
  ['19:29','schedule','outside_evening_window',0],['19:30','schedule','within_evening_window',0],
  ['22:00','schedule','within_evening_window',0],['22:01','schedule','outside_evening_window',0],
  ['00:00','schedule','outside_evening_window',0],['10:47','workflow_dispatch','manual_not_scheduled',0]
 ]){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ks-window-'));
  try{
   const iso=new Date('2026-12-01T'+hm+':00+09:00');
   const run=spawnSync('bash',['-e','-c',clock+guard],{cwd:dir,encoding:'utf8',env:{...process.env,FIXTURE_EPOCH:String(iso.getTime()/1000),EVENT_NAME:event,EVENT_CRON:event==='schedule'?'30 10 * * *':'',GITHUB_RUN_ID:'42',GITHUB_RUN_ATTEMPT:'2',GITHUB_OUTPUT:path.join(dir,'out'),GITHUB_STEP_SUMMARY:path.join(dir,'summary')}});
   assert.equal(run.status,code,run.stderr||run.stdout);
   const report=JSON.parse(fs.readFileSync(path.join(dir,'audit-window/report.json'),'utf8'));
   assert.equal(report.status,status);assert.equal(report.event,event);
   assert.equal(report.cron,event==='schedule'?'30 10 * * *':null);
   assert.equal(report.observed_utc,iso.toISOString().replace('.000Z','Z'));
   assert.equal(report.observed_jst,'2026-12-01T'+hm+':00+0900');
   assert.equal(report.run_id,'42');assert.equal(report.run_attempt,'2');
   const late=status==='outside_evening_window';
   assert.equal(report.audit_performed,!late);assert.equal(report.not_audited_reason,late?'github_schedule_delay_outside_window':null);
   assert.equal(fs.readFileSync(path.join(dir,'out'),'utf8'),'skipped='+late+'\n');
   assert.equal(fs.existsSync(path.join(dir,'summary')),late);
   assert.equal(fs.existsSync(path.join(dir,'audit-output/snapshot.json')),false);
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
 }
});

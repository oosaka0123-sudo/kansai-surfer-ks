'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),{archiveRecord,health}=require('../scripts/forecast-audit-archive.cjs'),{validateSnapshot}=require('../scripts/forecast-accuracy-audit.cjs');
const p={event:'schedule',head_branch:'main',status:'completed',conclusion:'success',path:'.github/workflows/forecast-audit-capture.yml',id:100,run_attempt:1,run_started_at:'2026-11-27T10:30:00Z'};
const m={...p,id:101,path:'.github/workflows/forecast-audit-wind.yml',run_started_at:'2026-11-28T02:13:00Z'};
const date='2026-11-28',snap={schema:1,captured_at:'2026-11-27T10:30:15Z',valid_jst:date,fields:['hour_jst','offshore_model_hs_m','period_s','wave_dir_deg','wind_ms','wind_dir_deg'],rows:['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto'].map(s=>({s,issued:'2026-11-27 19:05:00',marine:[35.7,134.1],weather:[35.5,134.1],values:[7,8,9,10].map(h=>[h,1,7,180,4,90]),private_note:'must not copy'})),missing:[],private_note:'must not copy'};
test('archive exact public allowlist and immutable key',()=>{const a=archiveRecord(p,snap,validateSnapshot);assert.equal(a.path,'forecasts/2026-11-28/100-1.json');assert.equal(a.record.snapshot.rows.length,9);assert.ok(!JSON.stringify(a).includes('private_note'));assert.equal(a.record.forecast_run_attempt,1)});
test('reject manual, failed, wrong workflow, late, incomplete, bad units and invalid coordinates',()=>{for(const change of [{event:'workflow_dispatch'},{conclusion:'failure'},{path:'other'},{run_started_at:'2026-11-27T09:00:00Z'}])assert.throws(()=>archiveRecord({...p,...change},snap,validateSnapshot));assert.throws(()=>archiveRecord(p,{...snap,rows:snap.rows.slice(1)},validateSnapshot));let bad=structuredClone(snap);bad.rows[0].values[0][1]=99;assert.throws(()=>archiveRecord(p,bad,validateSnapshot));bad=structuredClone(snap);bad.rows[0].weather=[90,999];assert.throws(()=>archiveRecord(p,bad,validateSnapshot))});
test('health gate never passes missing or manual capture',()=>{const a='forecasts/2026-11-28/100-1.json';assert.equal(health(date,[p],[m],[a]).healthy,true);assert.equal(health(date,[p],[m],[]).status.archive,'missing');assert.equal(health(date,[],[m],[]).healthy,false);assert.equal(health(date,[{...p,event:'workflow_dispatch'}],[m],[a]).healthy,false);assert.equal(health(date,[p],[],[a]).healthy,false)});
test('late GitHub schedule is reported as not audited, not as failure',()=>{
 const late={...p,id:102,run_started_at:'2026-11-27T18:49:00Z'};// 03:49 JST on the audit day
 let r=health(date,[late],[m],[]);assert.equal(r.status.forecast,'not_audited_schedule_delay');assert.equal(r.status.morning,'not_audited_no_forecast');assert.equal(r.result,'not_audited');assert.equal(r.audit_performed,false);assert.equal(r.healthy,false);
 const lateM={...m,id:103,run_started_at:'2026-11-28T11:27:00Z'};// 20:27 JST
 r=health(date,[p],[lateM],['forecasts/2026-11-28/100-1.json']);assert.equal(r.status.morning,'not_audited_schedule_delay');assert.equal(r.result,'not_audited');
 assert.equal(health(date,[],[],[]).result,'failed');
 assert.equal(health(date,[p],[m],[]).result,'failed');
 assert.equal(health(date,[{...late,conclusion:'failure'}],[m],[]).result,'failed');
 assert.equal(health(date,[p],[m],['forecasts/2026-11-28/100-1.json']).result,'audited');
});

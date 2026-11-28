'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const {archiveRecord,health}=require('../scripts/forecast-audit-archive.cjs');
const {validateSnapshot}=require('../scripts/forecast-accuracy-audit.cjs');
const {compare}=require('../scripts/amedas-wind-audit.cjs');
const {summarize:windSummary}=require('../scripts/wind-28day-summary.cjs');
const {build}=require('../scripts/retrospective-wave-audit.cjs');
const {summarize:waveSummary}=require('../scripts/wave-28day-summary.cjs');
const {evaluate}=require('../scripts/wave-calibration-holdout.cjs');
const stations={isonoura:['65042','和歌山'],kounohama:['53257','鳥羽'],ikumi:['71291','海陽'],komatsu:['71106','徳島'],irago:['51346','伊良湖'],shizunami:['50551','御前崎'],hamadutu:['61001','間人'],takahama:['57317','小浜'],hakuto:['69122','鳥取']};
const day=n=>new Date(Date.UTC(2026,9,n)).toISOString().slice(0,10);
test('28 synthetic days across archive, actual wind compare, rolling summary, retrospective wave and holdout',()=>{
 const archives=[],windDays=[],observations=[];
 for(let i=1;i<=28;i++){
  const date=day(i),prev=day(i-1),start=prev+'T10:30:00Z',run={event:'schedule',head_branch:'main',status:'completed',conclusion:'success',path:'.github/workflows/forecast-audit-capture.yml',id:100+i,run_attempt:1,run_started_at:start};
  const m={...run,id:200+i,path:'.github/workflows/forecast-audit-wind.yml',run_started_at:date+'T02:13:00Z'};
  const snapshot={schema:1,captured_at:prev+'T10:30:15Z',valid_jst:date,fields:['hour_jst','offshore_model_hs_m','period_s','wave_dir_deg','wind_ms','wind_dir_deg'],rows:Object.keys(stations).map(s=>({s,issued:prev+' 19:05:00',marine:[35.7,134.1],weather:[35.5,134.1],values:[7,8,9,10].map(h=>[h,2,8,180,4,90])})),missing:[]};
  const a=archiveRecord(run,snapshot,validateSnapshot);archives.push(a);assert.equal(health(date,[run],[m],[a.path]).healthy,true);
  const rows=Object.entries(stations).flatMap(([spot,[station_id,station_name]])=>[7,8,9,10].map(h=>({spot,station_id,station_name,time_jst:date+'T'+String(h).padStart(2,'0')+':00',latitude:35.5,longitude:134.1,representativeness:'land_station_proxy',speed_ms:3,direction_deg:90})));
  const comparison=compare(snapshot,{schema:1,date_jst:date,rows});
  windDays.push({event:'schedule',forecast_event:'schedule',run_id:m.id,run_attempt:1,forecast_run_id:run.id,forecast_run_attempt:1,snapshot,comparison});
  observations.push(...[7,8,9,10].map(h=>({spot:'hakuto',station_id:'synthetic',time_jst:date+'T'+String(h).padStart(2,'0')+':00',kind:'observed_significant_wave_height',unit:'m',hs_m:1.7,latitude:35.7,longitude:134.1,source_url:'https://example.invalid',representativeness:'same_location',location_note:'synthetic not real',quality_class:'final'})));
 }
 const end=day(28),w=windSummary(end,windDays);assert.equal(w.received_days,28);assert.equal(w.groups.find(g=>g.spot==='hakuto'&&g.station_id==='69122').matched_hours,112);
 const b=build(end,archives,observations);assert.equal(b.coverage.missing_forecast_dates.length,0);
 const r=waveSummary(end,b.manifest);assert.equal(r.days_with_matches,28);assert.equal(r.groups[0].n,112);
 const c=evaluate(end,b.manifest);assert.equal(c.reports[0].status,'shadow_candidate');assert.ok(Math.abs(c.reports[0].candidate_factor-.85)<1e-9);assert.equal(c.production_changes_allowed,false);
});

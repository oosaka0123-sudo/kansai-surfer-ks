'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const spots=['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto'];
const categories=['flat','ankle','shin','knee','thigh','waist','belly','chest','shoulder','head','overhead'];
const day=(d,n)=>new Date(Date.parse(d+'T00:00:00Z')+n*86400000).toISOString().slice(0,10);
const validDay=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&day(d,0)===d;
const timeOK=t=>typeof t==='string'&&/^\d{4}-\d{2}-\d{2}T(07|08|09|10):00$/.test(t)&&validDay(t.slice(0,10));
const parseInstant=t=>typeof t==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(t)?Date.parse(t):NaN;
const key=r=>r.spot+'|'+r.time_jst;
function evaluate(end,forecasts,observations,asOf=Date.now()){
 assert(validDay(end)&&Array.isArray(forecasts)&&Array.isArray(observations)&&Number.isFinite(asOf),'invalid input');
 const start=day(end,-27),pf=new Map(),ob=new Map(),rejected=[];
 function checkCommon(r){assert(r&&spots.includes(r.spot)&&timeOK(r.time_jst),'invalid spot/time; do not round');const d=r.time_jst.slice(0,10);assert(d>=start&&d<=end,'outside window');assert(categories.includes(r.category),'single canonical category required; range/set/unknown must be held');}
 for(const r of forecasts){
  checkCommon(r);
  assert(r.kind==='published_beach_size_forecast','not a published beach category');
  const u=new URL(r.source_url);assert(u.protocol==='https:'&&u.hostname==='kansai.rss7.net'&&!u.username&&!u.password&&!u.port,'not KS published source');
  const t=parseInstant(r.captured_at),v=Date.parse(r.time_jst+'+09:00'),local=new Date(t+32400000).toISOString();
  assert(t<v&&t<=asOf&&local.slice(0,10)===day(r.time_jst.slice(0,10),-1)&&local.slice(11,16)>='19:30'&&local.slice(11,16)<='22:00','not frozen previous evening forecast');
  assert(!pf.has(key(r)),'duplicate forecast');pf.set(key(r),r);
 }
 for(const r of observations){
  checkCommon(r);
  assert(r.kind==='consented_local_beach_observation'&&r.permission_confirmed===true&&r.source_type==='ks_local_report','observation admission gate');
  const observed=parseInstant(r.observed_at),reported=parseInstant(r.reported_at),v=Date.parse(r.time_jst+'+09:00');
  assert(observed===v&&reported>=observed&&reported<=asOf,'must be actual exact-hour observation with later report time');
  assert(!ob.has(key(r)),'multiple reports for same spot/hour require independent resolution; no cherry-pick');ob.set(key(r),r);
 }
 const pairs=[];
 for(const [k,p] of pf){
  const o=ob.get(k);if(!o){rejected.push({spot:p.spot,time_jst:p.time_jst,reason:'no_observation'});continue}
  pairs.push({spot:p.spot,time_jst:p.time_jst,error_steps:categories.indexOf(p.category)-categories.indexOf(o.category)});
 }
 const groups=spots.map(spot=>{const ps=pairs.filter(x=>x.spot===spot),n=ps.length,ratio=f=>n?ps.filter(f).length/n:null;return {spot,expected_hours:112,matched_hours:n,observed_days:new Set(ps.map(x=>x.time_jst.slice(0,10))).size,exact_agreement:ratio(x=>x.error_steps===0),within_one_agreement:ratio(x=>Math.abs(x.error_steps)<=1),overprediction:ratio(x=>x.error_steps>0),underprediction:ratio(x=>x.error_steps<0)}});
 return {schema:1,window_start:start,window_end:end,cohort:'offline_operator_verified_evening_beach_category',categories,source_and_consent_authentication:'not performed by CLI; verify independently before use',forecast_count:pf.size,observation_count:ob.size,matched_hours:pairs.length,unpaired_observation_count:[...ob.keys()].filter(k=>!pf.has(k)).length,groups,missing_observations:rejected,coefficient_changes_allowed:false};
}
module.exports={evaluate,categories};
if(require.main===module){try{const [end,p,o,out]=process.argv.slice(2);assert(out,'Usage: node scripts/surf-size-audit.cjs YYYY-MM-DD FORECASTS.json OBSERVATIONS.json OUTPUT.json');const r=evaluate(end,JSON.parse(fs.readFileSync(p,'utf8')),JSON.parse(fs.readFileSync(o,'utf8')));fs.writeFileSync(out,JSON.stringify(r,null,2)+'\n',{flag:'wx'});if(!r.matched_hours)process.exitCode=2}catch(e){console.error(e.message);process.exitCode=1}}

'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('shimanto/index.html','utf8');
const script=html.match(/<script id="shimanto-comparison-cache">([\s\S]*?)<\/script>/)[1];
const context={module:{exports:{}},Date,Number,Set};
vm.runInNewContext(script,context);
const {readCache}=context.module.exports;
const now=Date.parse('2026-12-30T09:00:00+09:00');
const fixture=()=>({schema:'ks-shimanto-comparison-v1',source_id:'fixture-only',timezone:'Asia/Tokyo',basis:'offshore_model',units:{wave_height:'m',wave_period:'s',wind_speed:'m/s',wind_direction:'deg'},generated_at:'2026-12-30T08:50:00+09:00',valid_at:'2026-12-30T09:00:00+09:00',rows:['ukibuchi','irino','futami','hirano','oki'].map(id=>({id,grid_verified:true,valid_at:'2026-12-30T09:00:00+09:00',wave_height:1.0,wave_period:9,wind_speed:0,wind_direction:180}))});
test('provider not approved, unknown source or wrong units cannot display',()=>{
 const data=fixture();assert.equal(readCache(data,now,''),null);
 assert.equal(readCache(data,now,'other'),null);
 data.units.wave_height='cm';assert.equal(readCache(data,now,'fixture-only'),null);
});
test('stale, future, invalid date and different target time rejected',()=>{
 for(const data of [ {...fixture(),generated_at:'2026-12-30T05:00:00+09:00'}, {...fixture(),generated_at:'2026-12-30T09:05:00+09:00'}, {...fixture(),generated_at:'2026-02-30T09:00:00+09:00'}, {...fixture(),valid_at:'2026-12-30T12:00:00+09:00'}])assert.equal(readCache(data,now,'fixture-only'),null);
});
test('five unique spots only; invalid individual rows stay unavailable',()=>{
 const d=fixture();d.rows[0].grid_verified=false;d.rows[1].valid_at='2026-12-30T10:00:00+09:00';d.rows[2].wave_height=null;d.rows[3].wind_speed=-1;
 const got=readCache(d,now,'fixture-only');
 assert.equal(got.rows[0].wave_height,null);assert.equal(got.rows[1].wave_height,null);assert.equal(got.rows[2].wave_height,null);assert.equal(got.rows[3].wind_speed,null);assert.equal(got.rows[4].wind_speed,0);
 d.rows[4].id='ukibuchi';assert.equal(readCache(d,now,'fixture-only'),null);
});
test('disabled page does not fetch or show fixture data',()=>{
 let fetched=0;
 vm.runInNewContext(script,{document:{getElementById:()=>({dataset:{cacheReady:'false',sourceApproval:''}})},fetch:()=>{fetched++;}});
 assert.equal(fetched,0);
 assert.match(html,/data-cache-ready="false" data-source-approval=""/);
});

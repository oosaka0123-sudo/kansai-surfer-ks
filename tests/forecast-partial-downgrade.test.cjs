const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const spots=['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto'];
const NOW=Date.parse('2026-12-01T14:50:00+09:00');
function pair(days){
 const time=Array.from({length:days*24},(_,i)=>new Date(Date.parse('2026-12-01T00:00:00Z')+3600000*i).toISOString().slice(0,16));
 const arr=v=>time.map(()=>v);
 return {marine:{hourly:{time,wave_height:arr(1),wave_period:arr(8),wave_direction:arr(180),swell_wave_height:arr(.8),swell_wave_period:arr(8),swell_wave_direction:arr(180)}},weather:{hourly:{time,wind_speed_10m:arr(2),wind_direction_10m:arr(0),weather_code:arr(0)}}};
}
for(const spot of spots)test(spot+' retains longer site forecast during short successful response, partial nulls and outage',async()=>{
 const h=fs.readFileSync(spot+'.html','utf8').replace(/\r\n/g,'\n'),start=h.indexOf('    var running=false'),end=h.indexOf('\n    render(null,null);',start);
 assert(start>=0&&end>start);const code=h.slice(start,end);
 const saved=pair(7),full=pair(10),short=pair(4),hole=pair(10);hole.weather.hourly.wind_speed_10m[12]=null;
 for(const scenario of ['short','hole','outage','full','noCache']){
  const renders=[],updated={},candidate=scenario==='short'||scenario==='noCache'?short:scenario==='hole'?hole:full;
  const c={latitude:1,longitude:1,getSpotConfig:()=>({LAT:1,LNG:1}),getJSON:async u=>{if(u.startsWith('data/')){if(scenario==='noCache')throw Error('missing');return {...saved,spot,updated_at:'2026-12-01 14:05:00'};}if(scenario==='outage')throw Error('offline');return u.includes('marine-api')?candidate.marine:candidate.weather;},render:(m,w)=>renders.push([m,w]),updated,Date:class extends Date{constructor(...args){super(...(args.length?args:[NOW]))}static now(){return NOW}},setTimeout:f=>f(),console:{warn(){}}};
  await vm.runInNewContext(code+'\nload()',c);
  const expected=scenario==='full'||scenario==='noCache'?candidate:saved;
  assert.equal(renders.at(-1)[0],expected.marine,scenario);assert.equal(renders.at(-1)[1],expected.weather,scenario);
  if(['short','hole','outage'].includes(scenario)){assert.match(updated.textContent,/14:05 JST/);assert.doesNotMatch(updated.textContent,/14:50 JST/);}
 }
});

for(const spot of spots)test(spot+' retains dated full forecast across refresh, expires it and labels partial days',async()=>{
 const h=fs.readFileSync(spot+'.html','utf8').replace(/\r\n/g,'\n'),start=h.indexOf('    var running=false'),end=h.indexOf('\n    render(null,null);',start),code=h.slice(start,end);
 let now=NOW,direct=pair(10),saved=pair(7),rendered,updated={};
 const full=direct,short=pair(4);
 const ctx={latitude:1,longitude:1,getSpotConfig:()=>({LAT:1,LNG:1}),getJSON:async u=>u.startsWith('data/')?{...saved,spot,updated_at:'2026-12-01 14:05:00'}:u.includes('marine-api')?direct.marine:direct.weather,render:(m,w)=>rendered=[m,w],updated,Date:class extends Date{constructor(...args){super(...(args.length?args:[now]))}static now(){return now}},setTimeout:f=>f(),console:{warn(){}}};
 vm.createContext(ctx);vm.runInContext(code,ctx);
 await vm.runInContext('load()',ctx);assert.equal(rendered[0],full.marine);
 direct=short;now+=600000;await vm.runInContext('load()',ctx);assert.equal(rendered[0],full.marine);assert.match(updated.textContent,/14:50 JST/);
 now+=7200000;await vm.runInContext('load()',ctx);assert.equal(rendered[0],saved.marine);assert.match(updated.textContent,/14:05 JST/);
 direct=pair(10);direct.marine.hourly.wave_height[239]=null;direct.marine.hourly.wave_height[233]=null;await vm.runInContext('load()',ctx);assert.equal(rendered[0],direct.marine);assert.match(updated.textContent,/^\u4e00\u90e8/);
});

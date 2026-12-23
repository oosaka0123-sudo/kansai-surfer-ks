const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const code=name=>fs.readFileSync('shimanto/'+name+'.js','utf8');
const start=Date.parse('2026-12-17T08:01:00+09:00');
const time=Array.from({length:240},(_,i)=>new Date(Date.UTC(2026,11,17,i)).toISOString().slice(0,16));
const series=value=>time.map(()=>value);
const marine={time,wave_height:series(1.5),wave_period:series(7),wave_direction:series(130)};
const wind={time,wind_speed_10m:series(0),wind_direction_10m:series(0),weather_code:series(1)};
const storage=()=>{const d=new Map();return {getItem:k=>d.get(k),setItem:(k,v)=>d.set(k,v)}};
function element() {
  return {dataset:{},style:{setProperty(){}},children:[],classList:{toggle(){}},
    addEventListener(){},setAttribute(){},append(...x){this.children.push(...x)},
    replaceChildren(...x){this.children=x},get lastChild(){return this.children.at(-1)}};
}
function run(id='ukibuchi',localStorage=storage(),at=start) {
  const calls=[0,0],nodes={},timers=new Map(),mode=['ok','ok'];
  async function fetch(url) {
    const response=data=>({ok:true,json:async()=>data});
    if(url.includes('spot-candidates')) return response({spots:[{id,beachReference:{lat:33,lon:133},tideStationCandidate:'L6'}]});
    if(url.includes('/tide/')) return response({station_id:'L6',observation:false,days:[{}],unit:'cm'});
    const index=+!url.includes('marine-api');
    calls[index]++;
    const state=mode[index];
    if(state==='offline'||(state==='once'&&calls[index]===1)) throw Error('offline');
    const h=structuredClone(index?wind:marine);
    if(state==='short') h.wave_height.fill(null,225);
    if(state==='empty') h[index?'wind_speed_10m':'wave_height'].fill(null);
    if(state==='wrong') h.time=['2026-10-01T00:00'];
    return response({timezone:'Asia/Tokyo',hourly:h});
  }
  const document={body:element(),addEventListener(){},createElement:element,
    getElementById:key=>nodes[key]??=element()};
  document.body.dataset.shimantoId=id;
  const env={document,console,fetch,localStorage,location:{origin:'https://kansai.rss7.net'},
    URLSearchParams,AbortController,Date:class extends Date {static now(){return at}},
    addEventListener(){},setTimeout(fn,ms){if(ms===1200)queueMicrotask(fn);else timers.set(ms,fn);return ms},
    clearTimeout:ms=>timers.delete(ms),setInterval(){}};
  env.window=env;
  vm.runInNewContext(code('forecast'),env);
  function embed() {
    const child={...env,parent:env,frameElement:{id:'shimanto-hourly'},ksShimanto:null,
      document:{...document,body:element(),querySelector:()=>({dataset:{defaultSpot:id}})}};
    child.window=child;
    vm.runInNewContext(code('forecast'),child);
    vm.runInNewContext(code('hourly/forecast-adapter'),child);
    return child;
  }
  return {source:env.ksShimanto,mode,nodes,calls,timers,embed,
    render:()=>vm.runInNewContext(code('conditions'),env)};
}
for(const id of ['ukibuchi','irino','futami','hirano','oki']) test(id+' shares the same two requests and keeps the 3-day graph',async()=>{
  const c=run(id);
  c.mode[0]='short';
  await c.render();
  const frame=c.embed();
  const r=await c.source.refresh();
  assert.deepEqual(c.calls,[1,1]);
  assert.equal(r.degraded,false);
  assert.equal(c.nodes.waveVal.textContent,'1.5 m');
  assert.match(c.nodes.windVal.textContent,/^0.0 m/);
  assert.equal(c.nodes['ks10-body'].children.length,10);
  assert.equal(c.nodes['ks10-body'].lastChild.lastChild.textContent,'データ不足');
  assert.equal(frame.KANTO_FORECAST_DATA.hourly.length,72);
  assert.equal(frame.KANTO_FORECAST_DATA.hourly[8].wave_height_m,1.5);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(frame.KANTO_FORECAST_DATA.tide.days.length,1);
  await Promise.all([c.source.refresh(true),c.source.refresh(true)]);
  assert.deepEqual(c.calls,[2,2]);
});
test('retries only the failed source',async()=>{
  const c=run();c.mode[1]='once';
  assert.equal((await c.source.refresh()).degraded,false);
  assert.deepEqual(c.calls,[1,2]);
});
test('all-null or wrong-date data never produces a success time, then recovers',async()=>{
  const c=run();c.mode.splice(0,2,'empty','wrong');await c.render();
  const r=await c.source.refresh();
  assert.equal(r.at,null);
  assert.equal(c.nodes['ks10-updated'].textContent,'取得不可');
  assert.equal(c.nodes['ks10-body'].children.length,1);
  c.mode.fill('ok');await c.timers.get(60000)();
  assert.equal(c.nodes.lastUpdate.textContent,'08:01');
  assert.equal(c.nodes['ks10-body'].children.length,10);
});
test('only the failing source uses an unexpired local copy with the original timestamp',async()=>{
  const cache=storage();await run('irino',cache).source.refresh();
  for(const [id,minutes,ok] of [['irino',25,true],['irino',181,false],['oki',5,false]]) {
    const c=run(id,cache,start+minutes*60000);
    c.mode[0]='offline';
    const r=await c.source.refresh();
    assert.equal(!!r.m,ok);
    assert.equal(r.degraded,true);
    assert.match(r.status,ok?/波 前回 08:01/:/波 取得不可/);
    assert.ok(r.w);
  }
});
test('no previous-day fallback or fabricated live timestamp',async()=>{
  const cache=storage();await run('oki',cache,start+15*3600000).source.refresh();
  const c=run('oki',cache,start+16*3600000);c.mode.fill('offline');
  assert.equal((await c.source.refresh()).at,null);
});
test('storage denied: preserves the in-memory response',async()=>{
  const c=run('hirano',{});await c.source.refresh();c.mode.fill('offline');
  assert.match((await c.source.refresh(true)).status,/前回.*前回/);
});

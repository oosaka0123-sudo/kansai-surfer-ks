'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),http=require('node:http'),path=require('node:path'),{spawn}=require('node:child_process'),os=require('node:os');
const spots=require('../shimane/spot-candidates.json').spots;
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const server=http.createServer((req,res)=>{const p=new URL(req.url,'http://localhost').pathname;const f=path.resolve('.','.'+p);if(!f.startsWith(process.cwd()+path.sep)||!fs.existsSync(f)||!fs.statSync(f).isFile()){res.writeHead(404);res.end();return}res.setHeader('Content-Type',p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html; charset=utf-8');res.end(fs.readFileSync(f))});
const inject=()=>{const orig=window.fetch;window.fetch=(input,init)=>{const u=new URL(typeof input==='string'?input:input.url,location.href);if(u.pathname.includes('/tide/')&&(window.top.ksTideOutage||new URL(window.top.location.href).searchParams.get('scenario')==='tide-off'))return Promise.reject(new Error('fixture tide outage'));if(!['api.open-meteo.com','marine-api.open-meteo.com'].includes(u.hostname))return orig(input,init);const marine=u.hostname.startsWith('marine'),mode=new URL(window.top.location.href).searchParams.get('scenario');if(window.top!==window&&window.top.document.body?.dataset.shimaneId){window.top.ksChildModelCalls=(window.top.ksChildModelCalls||0)+1;return Promise.reject(new Error('duplicate iframe forecast request denied'));}window.top.ksModelCalls=(window.top.ksModelCalls||0)+1;if(mode==='all-off'||mode==='wind-off'&&!marine)return Promise.reject(new Error('fixture outage'));const hours=Number(u.searchParams.get('forecast_days'))*24,t0=new Date(Date.now()+32400000).toISOString().slice(0,10)+'T00:00:00Z',time=Array.from({length:hours},(_,i)=>new Date(Date.parse(t0)+i*3600000).toISOString().slice(0,16));const hourly={time};for(const k of u.searchParams.get('hourly').split(','))hourly[k]=time.map((_,i)=>mode==='partial'&&marine&&i%24===12?null:({wave_height:1+i%12/10,wave_period:7,wave_direction:315,wind_speed_10m:3+i%6,wind_direction_10m:270,weather_code:80,temperature_2m:13,precipitation:0.2,precipitation_probability:20}[k]??null));return Promise.resolve(new Response(JSON.stringify({timezone:'Asia/Tokyo',hourly}),{headers:{'Content-Type':'application/json'}}));};};
async function main(){
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const url='http://127.0.0.1:'+server.address().port;
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'ks-shimane-chrome-'));
 let chrome,ws;
 try{
  const executable=process.env.CHROME||['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium','/opt/google/chrome/chrome'].find(p=>fs.existsSync(p))||'google-chrome';
  let port,diagnostics='';
  for(let attempt=0;attempt<2&&!port;attempt++){
   const dir=path.join(profile,'attempt-'+attempt);fs.mkdirSync(dir);
   let err='';
   chrome=spawn(executable,['--headless=new','--no-sandbox','--disable-gpu','--disable-dev-shm-usage','--disable-background-networking','--no-first-run','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+dir,'about:blank'],{stdio:['ignore','ignore','pipe']});
   chrome.on('error',e=>{err+=e.message});chrome.stderr.on('data',d=>{err=(err+d).slice(-5000)});
   const file=path.join(dir,'DevToolsActivePort');
   for(let i=0;i<300;i++){if(fs.existsSync(file)){port=fs.readFileSync(file,'utf8').split('\n')[0];break;}if(chrome.exitCode!==null)break;await pause(100);}
   if(!port){diagnostics+=err;chrome.kill();await pause(500);}
  }
  assert.ok(port,'Chrome launch failed: '+diagnostics);
  const targets=await(await fetch('http://127.0.0.1:'+port+'/json/list',{signal:AbortSignal.timeout(10000)})).json();
  ws=new WebSocket(targets.find(x=>x.type==='page').webSocketDebuggerUrl);
  await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});
  let id=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const [r,j]=pending.get(m.id);pending.delete(m.id);m.error?j(Error(m.error.message)):r(m.result)}};
  const send=(method,params={})=>new Promise((r,j)=>{const n=++id;pending.set(n,[r,j]);ws.send(JSON.stringify({id:n,method,params}))});
  const evalJS=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result.value};
  await send('Page.enable');await send('Runtime.enable');await send('Network.enable');
  // Remote embeds are not under test; external forecast calls are replaced with deterministic data.
  await send('Network.setBlockedURLs',{urls:['*embed.windy.com*','*maps.google.com/maps*','*fonts.googleapis.com*','*fonts.gstatic.com*','*cdnjs.cloudflare.com*']});
  await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+inject.toString()+')()'});
  for(const width of [390,1280]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:844,deviceScaleFactor:1,mobile:width===390});
   for(const s of spots){
    await send('Page.navigate',{url:url+'/'+s.page});
    let ready=false;
    for(let i=0;i<100;i++){ready=await evalJS("(()=>{const f=document.querySelector('#shimane-hourly')?.contentDocument;return document.querySelectorAll('#ks10-body tr').length===10&&!!f?.querySelector('[data-grid] [aria-current=time]')&&!!f?.defaultView?.KANTO_FORECAST_DATA?.tide?.days?.length&&!f.defaultView.KANTO_FORECAST_DATA.pending_sources.length})()").catch(()=>false);if(ready)break;await pause(150)}
    assert.ok(ready,s.id+' graphs and real stored tide load');
    const result=await evalJS("(()=>{const f=document.querySelector('#shimane-hourly').contentDocument;const d=f.querySelector('[data-compact-day=\"1\"]');d.click();const before=f.querySelector('[data-grid] [aria-current=time]')?.textContent;f.querySelector('[data-chart-scroll]').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));const after=f.querySelector('[data-grid] [aria-current=time]')?.textContent;f.querySelector('[data-grid] [data-compact-index=\"3\"]')?.click();const tapped=f.querySelector('[data-grid] [aria-current=time]')?.textContent;return {tapped,active:d.getAttribute('aria-pressed'),before,after,childCalls:window.ksChildModelCalls||0,parentCalls:window.ksModelCalls||0,waveHours:f.defaultView.KANTO_FORECAST_DATA.hourly.filter(h=>Number.isFinite(h.wave_height_m)).length,windHours:f.defaultView.KANTO_FORECAST_DATA.hourly.filter(h=>Number.isFinite(h.wind_speed_ms)).length,rainHours:f.defaultView.KANTO_FORECAST_DATA.hourly.filter(h=>Number.isFinite(h.precipitation_1h_mm)).length,rows:document.querySelectorAll('#ks10-body tr').length,tide:f.defaultView.KANTO_FORECAST_DATA.tide.days.length,outerOverflow:document.documentElement.scrollWidth>innerWidth+3,verdicts:[...document.querySelectorAll('#ks10-body tr')].every(r=>r.lastElementChild.textContent==='—')}})()");
    assert.equal(result.active,'true',s.id);assert.notEqual(result.before,result.after,s.id+' time selection');assert.notEqual(result.after,result.tapped,s.id+' table tap');assert.equal(result.rows,10);assert.equal(result.childCalls,0);assert.equal(result.parentCalls,2);assert.equal(result.waveHours,72);assert.equal(result.windHours,72);assert.equal(result.rainHours,72);assert.ok(result.tide>=365);assert.equal(result.outerOverflow,false,s.id+' page overflow');assert.equal(result.verdicts,true);console.log('BROWSER_OK '+s.id+' '+width+' '+JSON.stringify(result));
   }
  }
  const manual=await evalJS("(async()=>{const f=document.querySelector('#shimane-hourly').contentWindow;const before=f.KANTO_FORECAST_DATA;const calls=window.ksModelCalls;document.getElementById('refreshBtn').click();for(let i=0;i<100;i++){await new Promise(r=>setTimeout(r,50));if(f.KANTO_FORECAST_DATA!==before&&!f.KANTO_FORECAST_DATA.pending_sources.length&&window.ksModelCalls===calls+2)break;}return {changed:f.KANTO_FORECAST_DATA!==before,calls:window.ksModelCalls-calls,childCalls:window.ksChildModelCalls||0,wave:f.KANTO_FORECAST_DATA.hourly.filter(h=>Number.isFinite(h.wave_height_m)).length}})()");
  assert.deepEqual(manual,{changed:true,calls:2,childCalls:0,wave:72});console.log('SHARED_REFRESH_OK '+JSON.stringify(manual));
  const retained=await evalJS("(async()=>{const f=document.querySelector('#shimane-hourly').contentWindow;const before=f.KANTO_FORECAST_DATA.tide.days.length;window.ksTideOutage=true;await f.ksRefreshHourlyForecast();const p=f.KANTO_FORECAST_DATA;window.ksTideOutage=false;return {before,after:p.tide.days.length,status:p.tide.status,clock:document.getElementById('clockTag').textContent}})()");
  assert.ok(retained.before>=365);assert.equal(retained.after,retained.before);assert.equal(retained.status,'ok');assert.match(retained.clock,/^JST \d{2}:\d{2}$/);console.log('TIDE_CACHE_OK '+JSON.stringify(retained));
  for(const scenario of ['wind-off','all-off','partial','tide-off']){
   await send('Page.navigate',{url:url+'/'+spots[0].page+'?scenario='+scenario});
   let ready=false;for(let i=0;i<100;i++){ready=await evalJS("(()=>{const f=document.querySelector('#shimane-hourly')?.contentDocument;const p=f?.defaultView?.KANTO_FORECAST_DATA;return document.querySelectorAll('#ks10-body tr').length===10&&!!p?.tide&&!p.pending_sources.length})()").catch(()=>false);if(ready)break;await pause(150)}
   assert.ok(ready,scenario+' readiness');
   const r=await evalJS("(()=>{const p=document.querySelector('#shimane-hourly').contentDocument.defaultView.KANTO_FORECAST_DATA;return {status:p.status,wind:p.hourly.some(h=>h.wind_speed_ms!==null),wave:p.hourly.some(h=>h.wave_height_m!==null),daily:[...document.querySelectorAll('#ks10-body tr')].map(x=>x.children[2].textContent),header:document.getElementById('ks10-updated').textContent,tide:p.tide.days.length,tideStatus:p.tide.status,missingYears:p.tide.missing_years,weather:p.hourly.find(h=>h.weather_label)?.weather_label,weatherAria:document.querySelector('.ks10-weather')?.getAttribute('aria-label')}})()");
   if(scenario==='wind-off'){assert.equal(r.status,'marine_only');assert.equal(r.wind,false);assert.equal(r.wave,true);assert.match(r.header,/風取得不可/)}
   if(scenario==='all-off'){assert.equal(r.status,'model_unavailable');assert.equal(r.wind,false);assert.equal(r.wave,false);assert.match(r.header,/両API取得不可/)}
   if(scenario==='partial'){assert.equal(r.status,'model_only');assert.ok(r.daily.every(x=>x==='—'),'incomplete day must not display full-day range')}
   if(scenario==='tide-off'){assert.equal(r.tide,0);assert.equal(r.tideStatus,'unavailable');assert.ok(r.missingYears.length);}else assert.ok(r.tide>=365);if(scenario!=='wind-off'&&scenario!=='all-off'){assert.equal(r.weather,'雨');assert.equal(r.weatherAria,'雨');}console.log('OUTAGE_OK '+scenario+' '+JSON.stringify(r));
  }
  await send('Page.navigate',{url:url+'/shimane/hourly/koura.html'});
  let standalone=false;for(let i=0;i<100;i++){standalone=await evalJS("(()=>{const p=window.KANTO_FORECAST_DATA;return !!p&&!p.pending_sources.length&&p.hourly.filter(h=>Number.isFinite(h.wave_height_m)&&Number.isFinite(h.wind_speed_ms)).length===72&&!!document.querySelector('[data-grid] [aria-current=time]')})()").catch(()=>false);if(standalone)break;await pause(150);}
  assert.ok(standalone,'standalone chart must still fetch real model fields');assert.equal(await evalJS("window.ksModelCalls"),2);console.log('STANDALONE_OK');
 }finally{ws?.close();chrome?.kill();server.close();await pause(300);fs.rmSync(profile,{recursive:true,force:true})}
}
main().catch(e=>{console.error(e);process.exitCode=1});

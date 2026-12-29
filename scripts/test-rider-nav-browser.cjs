const {spawn,execFileSync}=require('node:child_process'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ks-ridernav-'));const chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=0','--user-data-dir='+dir,'about:blank'],{stdio:'ignore'});
const delay=ms=>new Promise(r=>setTimeout(r,ms));let ws;
(async()=>{let port;for(let i=0;i<50;i++){try{port=fs.readFileSync(path.join(dir,'DevToolsActivePort'),'utf8').split(/\r?\n/)[0];break}catch{}await delay(200)}if(!port)throw Error('Chrome not ready');
const targets=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();ws=new WebSocket(targets.find(x=>x.type==='page').webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});
let seq=0,pending=new Map(),candidate,active;const send=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
ws.onmessage=e=>{let a=JSON.parse(e.data);if(a.id){let p=pending.get(a.id);if(p){pending.delete(a.id);a.error?p.reject(a.error):p.resolve(a.result)}}else if(a.method==='Fetch.requestPaused'){if(a.params.request.url===active)send('Fetch.fulfillRequest',{requestId:a.params.requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'text/html; charset=utf-8'}],body:candidate.toString('base64')});else send('Fetch.continueRequest',{requestId:a.params.requestId})}};
const ev=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result.value};
await send('Page.enable');await send('Network.enable');await send('Network.setBypassServiceWorker',{bypass:true});await send('Fetch.enable',{patterns:[{urlPattern:'https://kansai.rss7.net/*',resourceType:'Document'}]});
for(const p of ['index.html','isonoura.html','isonoura_guide.html','forecast-10day/','rider/']){
 active='https://kansai.rss7.net/'+p+'?ks-rider-nav-qa=1';
 const res=await fetch(active);if(!res.ok)throw Error(p+' '+res.status);
 fs.writeFileSync(path.join(dir,'before.html'),Buffer.from(await res.arrayBuffer()));execFileSync('python',['scripts/patch-rider-nav.py','patch',path.join(dir,'before.html'),path.join(dir,'after.html')]);candidate=fs.readFileSync(path.join(dir,'after.html'));
 await send('Page.navigate',{url:active});
 for(let i=0;i<40;i++){if(await ev("!!document.querySelector('[data-ks-rider-link=footer]')"))break;await delay(150)}
 for(const w of [390,901,1280]){
 await send('Emulation.setDeviceMetricsOverride',{width:w,height:900,deviceScaleFactor:1,mobile:w<600});await delay(200);
 if(w===390)await ev("document.querySelector('#hamburger')?.click()");
 const x=await ev("(()=>{const m=document.querySelector('[data-ks-rider-link=menu]'),d=document.querySelector('[data-ks-rider-link=desktop]'),f=document.querySelector('[data-ks-rider-link=footer]'),h=document.querySelector('#hamburger'),r=e=>e?.getBoundingClientRect(),vis=e=>!!e&&r(e).width>0&&r(e).height>0&&getComputedStyle(e).visibility!=='hidden',v=innerWidth;return {viewport:v,menu:vis(m),desktop:vis(d),hamburger:vis(h),footer:!!f,href:f?.getAttribute('href'),headerLinkInView:!vis(d)||(r(d).left>=0&&r(d).right<=v+1),headerWidth:document.querySelector('header')?.scrollWidth,bodyWidth:document.documentElement.scrollWidth}})()");
 console.log(p,w,JSON.stringify(x));if(!x.footer||x.href!='/rider/'||!x.headerLinkInView||(w===390&&!x.menu)||(w!==390&&!x.desktop&&!x.hamburger))throw Error('nav validation '+p+' '+w);
 if(w===390)await ev("document.querySelector('#hamburger')?.click()");
 }
}
console.log('BROWSER_OK');
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>{ws?.close();chrome.kill()});

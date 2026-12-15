(async function(){
'use strict';const id=document.body.dataset.hokurikuId,$=s=>document.getElementById(s);const n=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
const get=async u=>{const c=new AbortController(),timer=setTimeout(()=>c.abort(),15000);try{const r=await fetch(u,{cache:'no-store',signal:c.signal});if(!r.ok){const e=Error('HTTP '+r.status);e.status=r.status;throw e;}return await r.json();}finally{clearTimeout(timer);}};
const modelStorageKey=u=>'ks-hokuriku-model-v1:'+u;
function validateModel(x,u){const times=x.hourly?.time,fields=new URL(u).searchParams.get('hourly').split(',');if(x.timezone!=='Asia/Tokyo'||(x.utc_offset_seconds!=null&&x.utc_offset_seconds!==32400)||!Array.isArray(times)||!times.length||new Set(times).size!==times.length||times.some(t=>typeof t!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:00$/.test(t))||fields.some(k=>!Array.isArray(x.hourly[k])||x.hourly[k].length!==times.length)||!x.hourly[fields[0]].some(Number.isFinite))throw Error('model schema');return x;}
function readSavedModel(u){try{const x=JSON.parse(localStorage.getItem(modelStorageKey(u)));const age=Date.now()-x.fetchedAt;const day=new Date(Date.now()+32400000).toISOString().slice(0,10);if(!Number.isFinite(age)||age<0||age>3600000||!validateModel(x.value,u).hourly.time.some(t=>t.startsWith(day+'T')))throw Error('expired');return {...x,stale:true};}catch(e){return null;}}
function saveModel(u,x){try{localStorage.setItem(modelStorageKey(u),JSON.stringify(x));}catch(e){}}
async function modelGet(u){let error;for(let i=0;i<2;i++){try{const x=validateModel(await get(u),u);const next={value:x,fetchedAt:Date.now(),stale:false};saveModel(u,next);return next;}catch(e){error=e;if(e.status>=400&&e.status<500)break;if(i===0)await new Promise(r=>setTimeout(r,750));}}const saved=readSavedModel(u);if(saved)return saved;console.warn('Hokuriku forecast unavailable',new URL(u).hostname,error?.status||error?.name||'unknown');throw error;}
const jst=i=>new Date(Date.now()+9*3600000+i*86400000).toISOString().slice(0,10);const now=()=>new Date(Date.now()+9*3600000).toISOString().slice(0,13)+':00';
const dirs=['北','北東','東','南東','南','南西','西','北西'],direction=v=>n(v)===null?'—':dirs[Math.round(v/45)%8];
const icon=v=>n(v)===null?'—':v===0||v===1?'☀️':v===2?'⛅':v===3?'☁️':[45,48].includes(v)?'🌫️':[51,53,55,56,57,61,63,65,66,67,80,81,82].includes(v)?'🌧️':[71,73,75,77,85,86].includes(v)?'🌨️':[95,96,99].includes(v)?'⛈️':'—';
const weatherLabel=v=>[0,1].includes(v)?'晴':v===2?'晴れ時々曇り':v===3?'曇り':[45,48].includes(v)?'霧':[51,53,55,56,57,61,63,65,66,67,80,81,82].includes(v)?'雨':[71,73,75,77,85,86].includes(v)?'雪':[95,96,99].includes(v)?'雷雨':'天気未取得';
const fmt=v=>n(v)===null?'—':v.toFixed(1);
const set=(id,value)=>{const e=$(id);if(e)e.textContent=value;};const clock=()=>set('clockTag','JST '+new Date().toLocaleTimeString('ja-JP',{timeZone:'Asia/Tokyo',hour:'2-digit',minute:'2-digit',hour12:false}));clock();setInterval(clock,30000);
const menu=$('hamburger'),panel=$('mobileMenu');if(menu&&panel){menu.setAttribute('aria-expanded','false');menu.addEventListener('click',()=>{const a=panel.classList.toggle('open');menu.classList.toggle('active',a);menu.setAttribute('aria-expanded',String(a));});document.addEventListener('keydown',e=>{if(e.key==='Escape'){panel.classList.remove('open');menu.classList.remove('active');menu.setAttribute('aria-expanded','false');}});}
const frame=$('hokuriku-hourly');window.addEventListener('message',e=>{if(e.origin===location.origin&&e.source===frame.contentWindow&&e.data?.type==='ks-hokuriku-frame-height'&&Number.isFinite(e.data.height)&&e.data.height>=300&&e.data.height<=2200)frame.style.height=Math.ceil(e.data.height)+'px';});
let configPending=null,spot=null;
function getConfig(){if(spot)return Promise.resolve(spot);if(!configPending)configPending=get('hokuriku/spot-candidates.json').then(c=>{spot=c.spots?.find(x=>x.id===id)||null;if(!spot)throw Error('spot config unavailable');return spot;}).finally(()=>configPending=null);return configPending;}
let modelPending=null,modelCache=null,modelAt=0,modelDay=null,lastGood=[null,null];
const FRESH=840000,RETRY=60000,MAX_STALE=3600000;
function available(r,day){return r?.status==='fulfilled'&&r.value?.hourly?.time?.some(t=>t.startsWith(day+'T'))&&Date.now()-r.fetchedAt>=0&&Date.now()-r.fetchedAt<=MAX_STALE;}
window.ksHokurikuModel=async function(requestedId,force=false){
 if(requestedId!==id)throw Error('spot mismatch');
 const spot=await getConfig();
 if(modelPending)return modelPending;
 const day=jst(0),age=Date.now()-modelAt;
 const complete=modelCache?.every(x=>x.status==='fulfilled'&&!x.stale);
 if(!force&&modelCache&&modelDay===day&&age>=0&&age<(complete?FRESH:RETRY))return modelCache.map(r=>r.status==='fulfilled'&&!available(r,day)?{status:'rejected',reason:'expired'}:r);
 const p='latitude='+spot.marineProbe.lat+'&longitude='+spot.marineProbe.lon+'&timezone=Asia%2FTokyo&forecast_days=10';
 const w='latitude='+spot.weatherProbe.lat+'&longitude='+spot.weatherProbe.lon+'&timezone=Asia%2FTokyo&forecast_days=10';
 modelPending=Promise.allSettled([modelGet('https://marine-api.open-meteo.com/v1/marine?'+p+'&hourly=wave_height,wave_period,wave_direction'),modelGet('https://api.open-meteo.com/v1/forecast?'+w+'&wind_speed_unit=ms&hourly=wind_speed_10m,wind_direction_10m,weather_code,temperature_2m,precipitation,precipitation_probability')]).then(results=>{
  modelCache=results.map((r,i)=>{if(r.status==='fulfilled'){const next={status:'fulfilled',...r.value};if(available(next,jst(0))){if(!next.stale)lastGood[i]=next;return next;}}return available(lastGood[i],jst(0))?{...lastGood[i],stale:true}:{status:'rejected',reason:'unavailable'};});
  modelAt=Date.now();modelDay=day;return modelCache;
 }).finally(()=>modelPending=null);
 return modelPending;
};
function dailyJudgment(){return null;}
const make=(tag,text,cls)=>{const el=document.createElement(tag);if(text!=null)el.textContent=text;if(cls)el.className=cls;return el};
function track(text,pct,kind){const wrap=make('div',null,'ks10-track');const bar=make('div',null,'ks10-fill ks10-'+kind);bar.style.setProperty('--ks10-fill',Math.max(0,Math.min(100,pct))+'%');wrap.append(bar,make('span',text,'ks10-val'));return wrap;}
let generation=0;async function refresh(force=false){const g=++generation;const [m,w]=await window.ksHokurikuModel(id,force);if(g!==generation)return;const a=m.status==='fulfilled'&&m.value.timezone==='Asia/Tokyo'?m.value.hourly:null,b=w.status==='fulfilled'&&w.value.timezone==='Asia/Tokyo'?w.value.hourly:null;const mi=new Map((a?.time||[]).map((v,i)=>[v,i])),wi=new Map((b?.time||[]).map((v,i)=>[v,i]));const at=(o,f,i)=>n(o?.[f]?.[i]);const k=now(),i=mi.get(k),j=wi.get(k);set('waveVal',fmt(at(a,'wave_height',i))+' m');set('periodVal',fmt(at(a,'wave_period',i))+' 秒');set('windVal',fmt(at(b,'wind_speed_10m',j))+' m/s '+direction(at(b,'wind_direction_10m',j)));set('swellVal',direction(at(a,'wave_direction',i)));const status=(m.stale?'波の前回データ・':'')+(w.stale?'風の前回データ・':'')+(a&&b?'':a?'風取得不可・':b?'波取得不可・':'両API取得不可');const stamp=new Date(Math.min(...[m,w].filter(r=>r.status==='fulfilled').map(r=>r.fetchedAt)));const missingNow=(a&&at(a,'wave_height',i)===null?'現在波高欠測・':'')+(b&&at(b,'wind_speed_10m',j)===null?'現在風速欠測・':'');set('lastUpdate',a||b?status+missingNow+'取得 '+stamp.toLocaleTimeString('ja-JP',{timeZone:'Asia/Tokyo',hour:'2-digit',minute:'2-digit'}):status);const body=$('ks10-body');const rows=await Promise.all(Array.from({length:10},async(_,d)=>{const date=jst(d),keys=Array.from({length:13},(_,i)=>date+'T'+String(i+5).padStart(2,'0')+':00');const waves=keys.map(k=>at(a,'wave_height',mi.get(k))).filter(v=>v!==null),winds=keys.map(k=>at(b,'wind_speed_10m',wi.get(k))).filter(v=>v!==null),dirs=keys.map(k=>at(b,'wind_direction_10m',wi.get(k))).filter(v=>v!==null);const counts=new Map();for(const v of dirs){const q=direction(v);counts.set(q,(counts.get(q)||0)+1);}const wd=[...counts].sort((a,b)=>b[1]-a[1])[0]?.[0]||'—';const lo=waves.length===13?Math.min(...waves):null,hi=waves.length===13?Math.max(...waves):null,avg=winds.length===13?winds.reduce((x,y)=>x+y,0)/winds.length:null;const verdict=dailyJudgment(keys,a,b,mi,wi,at);const row=make('tr');const append=(el)=>{const c=make('td');c.append(el);row.append(c);};append(make('span',date.slice(5).replace('-','/'),'ks10-date'));const wc=at(b,'weather_code',wi.get(date+'T09:00')),weatherIcon=make('span',icon(wc),'ks10-weather');weatherIcon.setAttribute('role','img');weatherIcon.setAttribute('aria-label',weatherLabel(wc));weatherIcon.title=weatherLabel(wc);append(weatherIcon);const waveTrack=track(lo===null?'—':fmt(lo)+'〜'+fmt(hi),hi===null?0:hi/3*100,'wave'),windTrack=track(fmt(avg),avg===null?0:avg/12*100,'wind');waveTrack.title='波高：'+waves.length+'/13時間';windTrack.title='風速：'+winds.length+'/13時間';append(waveTrack);append(windTrack);append(make('span',dirs.length===13?wd:'—','ks10-dir'));if(verdict){const label=make('span',null,'ks10-judgment ks10-'+verdict.result.action);label.append(make('span',verdict.result.emoji+' '+verdict.result.text,'ks10-judgment-main'),make('span',verdict.stars,'ks10-judgment-stars'));append(label);}else append(make('span','—'));return row;}));if(g!==generation)return;body.replaceChildren(...rows);set('ks10-updated',a||b?status+'取得時刻（古い方）：'+stamp.toLocaleString('ja-JP',{timeZone:'Asia/Tokyo'})+' JST':status);}
let refreshPending=null;
function refreshAll(force=false){
 if(refreshPending)return refreshPending;
 const btn=$('refreshBtn');if(btn)btn.disabled=true;
 refreshPending=(async()=>{try{await refresh(force);}catch(e){set('lastUpdate','設定・予報取得不可（自動再試行）');set('ks10-updated','設定・予報取得不可（自動再試行）');}
 try{const f=frame?.contentWindow;if(typeof f?.ksRefreshHourlyForecast==='function')await f.ksRefreshHourlyForecast(true);}catch(e){console.warn('Hokuriku hourly refresh unavailable');}})().finally(()=>{refreshPending=null;if(btn)btn.disabled=false;});
 return refreshPending;
}
$('refreshBtn')?.addEventListener('click',()=>void refreshAll(true));void refreshAll();setInterval(()=>{if(!document.hidden)void refreshAll();},60000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)void refreshAll();});
})();

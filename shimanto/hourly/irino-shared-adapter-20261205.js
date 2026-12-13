(async function(){
'use strict';const root=document.querySelector('[data-forecast]');if(!root)return;const id=root.dataset.defaultSpot,state=root.querySelector('[data-state]');
const get=async u=>{const r=await fetch(u,{cache:'no-store',signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error('HTTP '+r.status);return r.json()};
const n=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
const date=(i=0)=>new Date(Date.now()+9*3600000+i*86400000).toISOString().slice(0,10);
const dirs=['北','北北東','北東','東北東','東','東南東','南東','南南東','南','南南西','南西','西南西','西','西北西','北西','北北西'];
const direction=v=>n(v)===null?null:dirs[Math.round(v/22.5)%16];
const weather=v=>n(v)===null?'':v<=1?'晴':v===2?'晴れ時々曇り':v===3?'曇り':v<=48?'霧':v<=67?'雨':v<=86?'雪':'雷雨';
let spot,station,pending=null,started=false;
function publish(p){window.KANTO_FORECAST_DATA=p;if(typeof window.ksHourlySourceChanged==='function')window.ksHourlySourceChanged(p);if(!started){started=true;const s=document.createElement('script');s.src='./app.js?v=20261213-axisrollout';document.body.append(s);}}
async function readForecast(p){
  let parent;
  try{if(id==='irino'&&window.parent!==window&&window.frameElement?.id==='shimanto-hourly'&&window.parent.location.origin===location.origin&&window.parent.document.body?.dataset.shimantoId===id)parent=window.parent;}catch(e){}
  if(parent)for(let i=0;i<40;i++){
    if(typeof parent.ksIrinoForecast==='function'){try{return await parent.ksIrinoForecast(id);}catch(e){break;}}
    await new Promise(r=>setTimeout(r,100));
  }
  return Promise.allSettled([get('https://marine-api.open-meteo.com/v1/marine?'+p+'&hourly=wave_height,wave_period'),get('https://api.open-meteo.com/v1/forecast?'+p+'&wind_speed_unit=ms&hourly=wind_speed_10m,wind_direction_10m,weather_code,temperature_2m,precipitation,precipitation_probability')]);
}
async function collect(){const waits=new Set(['model','tide']),result={m:null,w:null,t:[]};
const build=()=>{const mi=new Map((result.m?.hourly?.time||[]).map((v,i)=>[v,i])),wi=new Map((result.w?.hourly?.time||[]).map((v,i)=>[v,i]));const at=(o,f,i)=>n(o?.hourly?.[f]?.[i]);const hourly=Array.from({length:72},(_,i)=>{const k=date(Math.floor(i/24))+'T'+String(i%24).padStart(2,'0')+':00',a=mi.get(k),b=wi.get(k);return {time:k+':00+09:00',wave_height_m:at(result.m,'wave_height',a),period_s:at(result.m,'wave_period',a),wind_speed_ms:at(result.w,'wind_speed_10m',b),wind_direction_label:direction(at(result.w,'wind_direction_10m',b)),weather_label:weather(at(result.w,'weather_code',b)),temperature_c:at(result.w,'temperature_2m',b),precipitation_1h_mm:at(result.w,'precipitation',b),precipitation_probability_pct:at(result.w,'precipitation_probability',b)};});return {status:result.m||result.w?'model_only':'model_unavailable',spot:{id,name:spot.name},wave_metric_label:'沖合モデル波高',model_notice:'沖合モデル波高は現地の砕波サイズではありません。',updated_at:result.m||result.w?new Date().toISOString():null,hourly,tide:{station,station_id:spot.tideStationCandidate,datum:'気象庁潮位表基準面',unit:'cm',days:result.t},pending_sources:[...waits]};};
const p='latitude='+spot.beachReference.lat+'&longitude='+spot.beachReference.lon+'&timezone=Asia%2FTokyo&forecast_days=3';
const settle=async(key,fn)=>{try{await fn()}catch(e){console.warn(key+' unavailable')}finally{waits.delete(key);publish(build());}};
await Promise.all([settle('model',async()=>{const [m,w]=await readForecast(p);if(m.status==='fulfilled'&&m.value.timezone==='Asia/Tokyo')result.m=m.value;if(w.status==='fulfilled'&&w.value.timezone==='Asia/Tokyo')result.w=w.value;}),settle('tide',async()=>{const ys=[...new Set([0,1,2].map(i=>date(i).slice(0,4)))];const r=await Promise.allSettled(ys.map(y=>get('../tide/'+spot.tideStationCandidate+'-'+y+'.json')));result.t=r.flatMap(x=>x.status==='fulfilled'&&x.value.station_id===spot.tideStationCandidate&&x.value.observation===false&&x.value.unit==='cm'&&Array.isArray(x.value.days)?x.value.days:[]);})]);return build();}
function refresh(){if(!pending)pending=collect().finally(()=>pending=null);return pending;}
try{const c=await get('../spot-candidates.json');spot=c.spots.find(s=>s.id===id);if(!spot)throw Error('spot');station=spot.tideStationCandidate==='L6'?'高知下田':'土佐清水';window.ksRefreshHourlyForecast=refresh;await refresh();}catch(e){if(state)state.textContent='予報データを取得できません';}
})();
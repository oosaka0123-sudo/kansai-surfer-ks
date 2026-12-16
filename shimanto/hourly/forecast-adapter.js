(() => {
  'use strict';
  const root=document.querySelector('[data-forecast]');
  const source=window.ksShimanto;
  if (!source || source.id!==root.dataset.defaultSpot) {
    root.querySelector('[data-state]').textContent='予報を読み込めません。再読み込みしてください。';
    return;
  }
  const day=i=>new Date(Date.now()+9*3600000+i*86400000).toISOString().slice(0,10);
  const dirs=['北','北北東','北東','東北東','東','東南東','南東','南南東','南','南南西','南西','西南西','西','西北西','北西','北北西'];
  const weather=v=>v===null?'':v<=1?'晴':v===2?'晴れ時々曇り':v===3?'曇り':v<=48?'霧':v<=67?'雨':v<=86?'雪':'雷雨';
  const tideDays=new Map(), loading=new Set();
  let current,started=false;
  async function loadTide(id,year) {
    const key=id+'-'+year;
    if (tideDays.has(key)||loading.has(key)) return;
    loading.add(key);
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),10000);
    try {
      const r=await fetch('../tide/'+key+'.json',{signal:controller.signal});
      if (!r.ok) return;
      const t=await r.json();
      if (t.station_id===id && t.observation===false && t.unit==='cm' && Array.isArray(t.days))
        tideDays.set(key,t.days);
    } catch { /* Keep the wave and wind graph available. */ }
    finally { clearTimeout(timer); loading.delete(key); draw(); }
  }
  function lookup(data) {
    const h=data?.hourly, index=new Map((h?.time||[]).map((v,i)=>[v,i]));
    return (k,f)=>{
      const v=h?.[f]?.[index.get(k)];
      return Number.isFinite(v)?v:null;
    };
  }
  function draw() {
    const {m,w,spot,at,status,degraded}=current;
    const marine=lookup(m), wind=lookup(w);
    const hourly=Array.from({length:72},(_,i)=>{
      const k=day(Math.floor(i/24))+'T'+String(i%24).padStart(2,'0')+':00';
      const angle=wind(k,'wind_direction_10m');
      return {
        time:k+':00+09:00',wave_height_m:marine(k,'wave_height'),period_s:marine(k,'wave_period'),
        wind_speed_ms:wind(k,'wind_speed_10m'),wind_direction_label:angle===null?null:dirs[Math.round(angle/22.5)%16],
        weather_label:weather(wind(k,'weather_code')),temperature_c:wind(k,'temperature_2m'),
        precipitation_1h_mm:wind(k,'precipitation'),precipitation_probability_pct:wind(k,'precipitation_probability')
      };
    });
    const station_id=spot?.tideStationCandidate;
    const data={
      status:m||w?'model_only':'model_unavailable',forecast_status:degraded?status:'',hourly,
      spot:{id:source.id,name:spot?.name},wave_metric_label:'波高',
      model_notice:'沖合モデル波高は現地の砕波サイズではありません。',
      updated_at:at?new Date(at).toISOString():null,
      tide:{station:station_id==='L6'?'高知下田':station_id?'土佐清水':'',station_id,
        datum:'気象庁潮位表基準面',unit:'cm',days:[...tideDays.values()].flat()},
      pending_sources:loading.size?['tide']:[]
    };
    window.KANTO_FORECAST_DATA=data;
    window.ksHourlySourceChanged?.(data);
    if (!started) {
      started=true;
      const script=document.createElement('script');
      script.src='./app.js?v=20261217';
      document.body.append(script);
    }
  }
  const unsubscribe=source.subscribe(result=>{
    current=result;
    const id=result.spot?.tideStationCandidate;
    if (id) for (const year of new Set([day(0).slice(0,4),day(2).slice(0,4)])) loadTide(id,year);
    draw();
  });
  window.addEventListener('pagehide',e=>{if(!e.persisted) unsubscribe();});
  window.ksRefreshHourlyForecast=async()=>{
    await source.refresh();
    return window.KANTO_FORECAST_DATA;
  };
  source.refresh();
})();

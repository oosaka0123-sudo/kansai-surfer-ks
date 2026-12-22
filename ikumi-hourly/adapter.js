/* 生見専用：沖合モデル波高・地点固有の降水量と気象庁甲浦(L7)の推算潮位。実測ではない。 */
(async function () {
  "use strict";
  const root = document.querySelector("[data-forecast]");
  const state = root?.querySelector("[data-state]");
  if (!root) return;
  const modelURL = () => "../data/spot_ikumi.json?hourly_view=" + Date.now();
  const forecastCoords = Object.freeze({latitude: 33.50, longitude: 134.30});
  const nullNum = v => typeof v === "number" && Number.isFinite(v) ? v : null;
  const timeKey = value => typeof value === "string" ? value.slice(0,16) : "";
  const dateJst = (delta = 0) => {
    const j = new Date(Date.now() + 9 * 3600000 + delta*86400000);
    return j.toISOString().slice(0,10);
  };
  const weatherLabel = code => {
    if (code === null) return "";
    if (code <= 1) return "晴";
    if (code === 2) return "晴れ時々曇り";
    if (code === 3) return "曇り";
    if (code <= 48) return "霧";
    if (code <= 57) return "小雨";
    if (code <= 67) return "雨";
    if (code <= 77) return "雪";
    if (code <= 82) return "雨";
    if (code <= 86) return "雪";
    if (code >= 95) return "雷雨";
    return "";
  };
  const dirs16 = ["北","北北東","北東","東北東","東","東南東","南東","南南東","南","南南西","南西","西南西","西","西北西","北西","北北西"];
  const direction = degrees => degrees === null ? null : dirs16[Math.round(((degrees % 360)+360)%360/22.5)%16];
  const findIndex = obj => new Map(Array.isArray(obj?.hourly?.time) ? obj.hourly.time.map((time,i)=>[timeKey(time),i]) : []);
  const take = (obj, prop, idx) => idx !== undefined && Array.isArray(obj?.hourly?.[prop]) ? nullNum(obj.hourly[prop][idx]) : null;
  const fromSource = (source, precipitation) => {
    const marine = source?.marine, weather = source?.weather;
    const wIndex = findIndex(weather), pIndex = findIndex(precipitation);
    const mIndex = findIndex(marine);
    const keys = Array.from({length:72},(_,n)=>dateJst(Math.floor(n/24))+"T"+String(n%24).padStart(2,"0")+":00");
    const hourly = keys.map(key => {
      const mi=mIndex.get(key), wi=wIndex.get(key), pi=pIndex.get(key);
      const dir=take(weather,"wind_direction_10m",wi), code=take(weather,"weather_code",wi);
      const modelWave=take(marine,"wave_height",mi);
      const rainVal=take(precipitation,"precipitation",pi);
      const probVal=take(precipitation,"precipitation_probability",pi);
      // Open-Meteo times are explicitly JST; do not interpret them as UTC.
      return {
        time:key+":00+09:00",
        wave_height_m:modelWave,
        period_s:take(marine,"wave_period",mi),
        wind_speed_ms:take(weather,"wind_speed_10m",wi),
        wind_direction_label:direction(dir),
        weather_label:weatherLabel(code),
        temperature_c:take(weather,"temperature_2m",wi),
        precipitation_1h_mm:rainVal!==null&&rainVal>=0&&rainVal<=500?rainVal:null,
        precipitation_probability_pct:probVal!==null&&probVal>=0&&probVal<=100?probVal:null
      };
    });
    return {
      status:source?"model_only":"model_unavailable",
      spot:{name:"生見",id:"ikumi"},
      wave_metric_label:"沖合モデル波高",
      model_notice:"Open-Meteoの沖合モデル波高です。生見で実際に割れる波の高さ・サイズではありません。",
      updated_at:source?.updated_at || null,
      hourly,
      tide:{station:"甲浦",station_id:"L7",datum:"気象庁潮位表基準面",unit:"cm",days:[]}
    };
  };
  async function fetchJSON(url,ms=12000) {
    const abort=new AbortController(), id=setTimeout(()=>abort.abort(),ms);
    try {
      const res=await fetch(url,{cache:"no-store",signal:abort.signal});
      if (!res.ok) throw new Error(url+" : HTTP "+res.status);
      return await res.json();
    } finally {clearTimeout(id);}
  }
  const rainFallbackURL = () => "./rain.php?hourly_rain=" + Date.now();
  function validateRain(json) {
    const raw = json?.hourly;
    if(!Array.isArray(raw?.time)||!Array.isArray(raw?.precipitation)||!Array.isArray(raw?.precipitation_probability))
      throw new Error("Rain data missing hourly arrays");
    if(raw.time.length!==raw.precipitation.length||raw.time.length!==raw.precipitation_probability.length)
      throw new Error("Rain data array length mismatch");
    // Accept values only when source matches intended model location (nearest grid may differ).
    const lat=nullNum(json.latitude),lng=nullNum(json.longitude);
    if(lat===null||lng===null||Math.abs(lat-forecastCoords.latitude)>0.2||Math.abs(lng-forecastCoords.longitude)>0.2)
      throw new Error("Rain model returned unexpected geographic region");
    if(!usable(json,"precipitation")&&!usable(json,"precipitation_probability"))
      throw new Error("Rain data has no usable values in 3-day JST window");
    return json;
  }
  async function rainData() {
    const params = new URLSearchParams({
      latitude:String(forecastCoords.latitude),longitude:String(forecastCoords.longitude),
      hourly:"precipitation,precipitation_probability",
      timezone:"Asia/Tokyo",forecast_days:"4"
    });
    try {
      return validateRain(await fetchJSON("https://api.open-meteo.com/v1/forecast?"+params.toString(),8000));
    } catch (directError) {
      console.warn("Direct Open-Meteo rain unavailable; trying same-origin fallback",directError);
      return validateRain(await fetchJSON(rainFallbackURL(),10000));
    }
  }
  async function loadKannoura() {
    const years=[...new Set([0,1,2].map(offset=>dateJst(offset).slice(0,4)))];
    const results=await Promise.allSettled(years.map(async year=>{
      if(!["2026","2027"].includes(year))return [];
      const raw=await fetchJSON("./data/L7-"+year+".json",12000);
      if(raw.station_id!=="L7"||raw.unit!=="cm"||raw.datum!=="気象庁潮位表基準面"||raw.observation!==false||!Array.isArray(raw.days))throw new Error("Tide station provenance mismatch");
      return raw.days;
    }));
    return results.flatMap(result=>result.status==="fulfilled"?result.value:[]);
  }
  function usable(obj,field){const h=obj?.hourly;return Array.isArray(h?.time)&&Array.isArray(h[field])&&h.time.some((t,i)=>typeof t==="string"&&t.slice(0,10)>=dateJst()&&t.slice(0,10)<=dateJst(2)&&nullNum(h[field][i])!==null&&h[field][i]>=0);}
  let pendingRefresh=null;
  async function collectForecast(progress){
    if(!window.KANTO_FORECAST_DATA&&state)state.textContent="予報読み込み中";
    const pending=new Set(["model","rain","tide"]);
    const results={model:null,rain:null,tide:null};
    function build(){
      const candidate=results.model;
      const stamp=candidate?.updated_at;
      const t=typeof stamp==="string"?stamp.replace(" ","T"):"";
      const at=Date.parse(/(?:Z|[+-]\d{2}:\d{2})$/i.test(t)?t:t+"+09:00");
      const age=Date.now()-at;
      const fresh=candidate?.spot==="ikumi" && usable(candidate?.marine,"wave_height") && usable(candidate?.weather,"wind_speed_10m") && Number.isFinite(age) && age>=-300000 && age<86400000;
      const payload=fromSource(fresh?candidate:null,results.rain);
      payload.tide.days=Array.isArray(results.tide)?results.tide:[];
      payload.pending_sources=Array.from(pending);
      return payload;
    }
    function publish(payload){
      window.KANTO_FORECAST_DATA=payload;
      if(typeof window.ksHourlySourceChanged==="function"){
        try{window.ksHourlySourceChanged(payload);}catch(e){console.warn("Hourly rendering failed",e);}
      }
    }
    async function settle(key,request){
      try{results[key]=await request;}
      catch(e){console.warn("Hourly "+key+" unavailable; missing values remain blank",e);}
      finally{pending.delete(key);}
      if(progress&&pending.size){const payload=build();publish(payload);progress();}
    }
    await Promise.all([settle("model",fetchJSON(modelURL())),settle("rain",rainData()),settle("tide",loadKannoura())]);
    const payload=build();
    if(payload.status==="model_unavailable")console.warn("Hourly wave/wind unavailable or stale; independent tide/rain retained");
    publish(payload);if(progress)progress();
    return payload;
  }
  function refreshForecast(progress){
    if(pendingRefresh)return pendingRefresh;
    pendingRefresh=collectForecast(progress).finally(()=>{pendingRefresh=null;});
    return pendingRefresh;
  }
  window.ksRefreshHourlyForecast=refreshForecast;
  let appStarted=false;
  function startApp(){
    if(appStarted)return;
    appStarted=true;
    const script=document.createElement("script");
    script.src="./app.js?v=20261215-resilience";
    script.onerror=()=>{if(state)state.textContent="グラフ読み込みに失敗しました";};
    document.body.appendChild(script);
  }
  try {
    await refreshForecast(startApp);
  } catch(error) {
    console.warn("Kounohama hourly source unavailable",error);
    if(state)state.textContent="時間別データを取得できません";
    const empty=document.querySelector("[data-chart-empty]");
    if(empty){empty.hidden=false;empty.textContent="予報データ取得不可（数値は補完しません）";}
  }
})();

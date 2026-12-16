// Shared by the spot page and its same-origin chart, in either load order.
(() => {
  'use strict';
  const id = document.body.dataset.shimantoId ||
    document.querySelector('[data-forecast]')?.dataset.defaultSpot;
  if (!['ukibuchi','irino','futami','hirano','oki'].includes(id)) return;
  let owner = window;
  try {
    if (window.frameElement?.id === 'shimanto-hourly' &&
        parent.location.origin === location.origin && parent.document.body.dataset.shimantoId === id)
      owner = parent;
  } catch { /* Standalone chart */ }
  if (owner.ksShimanto?.id === id) {
    window.ksShimanto = owner.ksShimanto;
    return;
  }

  const hour = () => new Date(Date.now()+9*3600000).toISOString().slice(0,13)+':00';
  const clock = time => new Date(time+9*3600000).toISOString().slice(11,16);
  const specs = [
    ['波','https://marine-api.open-meteo.com/v1/marine','wave_height,wave_period,wave_direction'],
    ['風','https://api.open-meteo.com/v1/forecast','wind_speed_10m,wind_direction_10m,weather_code,temperature_2m,precipitation,precipitation_probability']
  ];
  let config, pending, latest, retryTimer, failures=0;
  const listeners = new Set(), good = new Map();
  async function get(url) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch(url, {cache:'no-store',signal:controller.signal});
      if (!response.ok) throw Error('HTTP '+response.status);
      return await response.json();
    } finally { clearTimeout(timer); }
  }
  async function retry(fn) {
    try { return await fn(); }
    catch {
      await new Promise(resolve => setTimeout(resolve,1200));
      return fn();
    }
  }
  function usable(data,field,slot) {
    const h = data?.hourly;
    if (data?.timezone !== 'Asia/Tokyo' || !Array.isArray(h?.time) ||
        !Array.isArray(h[field])) return false;
    const index = h.time.indexOf(slot);
    return index >= 0 && Number.isFinite(h[field][index]) && h[field][index] >= 0;
  }
  async function read(spot, spec, slot) {
    const [label,endpoint,fields] = spec;
    const field = fields.split(',')[0];
    const {lat,lon} = spot.beachReference;
    const key = ['ks-shimanto-v1',id,lat,lon,field].join(':');
    const params = new URLSearchParams({latitude:lat,longitude:lon,timezone:'Asia/Tokyo',forecast_days:10});
    if (label === '風') params.set('wind_speed_unit','ms');
    const url = endpoint+'?'+params+'&hourly='+fields;
    try {
      const data = await retry(async () => {
        const value = await get(url);
        if (!usable(value,field,slot)) throw Error('No matching JST values');
        return value;
      });
      const entry = {data,at:Date.now(),day:slot.slice(0,10)};
      good.set(key,entry);
      try { owner.localStorage.setItem(key,JSON.stringify(entry)); } catch {}
      return {...entry,label,stale:false};
    } catch {
      let saved = good.get(key);
      try { saved ||= JSON.parse(owner.localStorage.getItem(key)); } catch {}
      const age = Date.now()-saved?.at;
      if (saved?.day === slot.slice(0,10) && Number.isFinite(saved.at) &&
          age >= 0 && age <= 3*3600000 && usable(saved.data,field,slot))
        return {...saved,label,stale:true};
      return {label,stale:true};
    }
  }
  async function collect(slot) {
    try {
      config ||= await retry(async () => {
        const c = await get('/shimanto/spot-candidates.json');
        const spot = c.spots.find(s => s.id === id);
        if (!Number.isFinite(spot?.beachReference?.lat) || !Number.isFinite(spot.beachReference.lon))
          throw Error('Unknown spot');
        return spot;
      });
    } catch {
      return {slot,status:'地点情報を取得できません',degraded:true};
    }
    const sources = await Promise.all(specs.map(spec => read(config,spec,slot)));
    const available = sources.filter(s => s.data);
    const at = available.length ? Math.min(...available.map(s => s.at)) : null;
    const degraded = sources.some(s => s.stale);
    const status = !available.length ? '波・風を取得できません' : degraded ?
      sources.map(s => s.label+' '+(!s.data ? '取得不可' : (s.stale?'前回 ':'')+clock(s.at))).join(' ／ ') :
      clock(at);
    return {slot,spot:config,m:sources[0].data,w:sources[1].data,at,status,degraded};
  }
  function refresh(force=false) {
    if (pending) return pending;
    const slot = hour();
    if (!force && latest?.slot === slot && Date.now()>=latest.checked && Date.now()-latest.checked < (latest.degraded?60000:900000))
      return Promise.resolve(latest);
    clearTimeout(retryTimer);
    pending = collect(slot).then(result => {
      if (slot !== hour()) {
        return collect(hour()).then(publish);
      }
      return publish(result);
    }).finally(() => { pending = null; });
    return pending;
  }
  function publish(result) {
      latest = {...result,checked:Date.now()};
      for (const handler of listeners) {
        try { handler(latest); } catch (error) { console.warn('Forecast display',error); }
      }
      if (latest.degraded) {
        const delay=Math.min(900000,60000*2**Math.min(failures++,4));
        retryTimer=setTimeout(() => { if (!owner.document.hidden) return refresh(true); },delay);
      } else failures=0;
      return latest;
  }
  owner.ksShimanto = window.ksShimanto = {
    id,refresh,
    subscribe(fn) {
      listeners.add(fn);
      if (latest) fn(latest);
      return () => listeners.delete(fn);
    }
  };
  owner.addEventListener('online',() => { if (latest?.degraded) refresh(true); });
  owner.document.addEventListener('visibilitychange',() => {
    if (!owner.document.hidden) refresh();
  });
  owner.setInterval(() => refresh(),900000);
})();

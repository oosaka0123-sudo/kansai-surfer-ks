"""Pinned Irino-only forecast patch."""
from pathlib import Path
import hashlib
import sys

ROOT='irino.html'
CHILD='shimanto/hourly/irino.html'
PARENT_JS='shimanto/irino-shared-forecast-20261205.js'
CHILD_JS='shimanto/hourly/irino-shared-adapter-20261205.js'
BASE={
ROOT:'acac205a681c167351e8b6c89405907ea8a745668b09d9f63795210d221e12be',
'shimanto/unified.js':'2b3250f5ee97829c13a748f4e8b7a767ab2ef0c6675c4a118221f7bfaf242dc8',
'shimanto/hourly/adapter.js':'8b42879d8b3626737191a269050a27d153dc349b3e7906bf24f0095f198aef4d',
CHILD:'faf9d37448a8ba354586b54e6b553153347d2c1f72fb448c1e67af5a12f03bcb'}
def edit(s,old,new,count=1):
    if s.count(old)!=count: raise RuntimeError('Unknown baseline markup')
    return s.replace(old,new)

def transform(src):
    for path,digest in BASE.items():
        if hashlib.sha256(src[path]).hexdigest()!=digest:
            raise RuntimeError('Live baseline changed: '+path)
    root=edit(src[ROOT].decode(),'shimanto/unified.js?v=20261128-5',PARENT_JS)
    root=edit(root,'shimanto/hourly/irino.html?v=20261128-2',CHILD+'?v=20261205-shared',2)
    child=edit(src[CHILD].decode(),'./adapter.js?v=20261128-2','./'+Path(CHILD_JS).name)
    parent=src['shimanto/unified.js'].decode()
    prefix="const config=await get('shimanto/spot-candidates.json').catch(()=>null),spot=config?.spots.find(x=>x.id===id);"
    parent=edit(parent,prefix,"""const configReady=get('shimanto/spot-candidates.json').then(c=>c.spots?.find(x=>x.id===id)||null).catch(()=>null);
let inFlight=null,cached=null,day=null,at=0;
window.ksIrinoForecast=async (requestedId,force=false)=>{
  if(requestedId!=='irino'||requestedId!==id)throw Error('spot mismatch');
  const spot=await configReady;if(!spot)throw Error('spot configuration unavailable');
  if(inFlight)return inFlight;
  const today=jst(0),age=Date.now()-at;
  if(!force&&cached&&day===today&&age>=0&&age<(cached.every(x=>x.status==='fulfilled')?900000:30000))return cached;
  const p='latitude='+spot.beachReference.lat+'&longitude='+spot.beachReference.lon+'&timezone=Asia%2FTokyo&forecast_days=10';
  const read=async url=>{const x=await get(url);if(x.timezone!=='Asia/Tokyo'||!Array.isArray(x.hourly?.time)||!x.hourly.time.length)throw Error('forecast response');return x;};
  inFlight=Promise.allSettled([
    read('https://marine-api.open-meteo.com/v1/marine?'+p+'&hourly=wave_height,wave_period,wave_direction'),
    read('https://api.open-meteo.com/v1/forecast?'+p+'&wind_speed_unit=ms&hourly=wind_speed_10m,wind_direction_10m,weather_code,temperature_2m,precipitation,precipitation_probability')
  ]).then(x=>{cached=x;day=today;at=Date.now();return x;}).finally(()=>{inFlight=null;});
  return inFlight;
};
const spot=await configReady;""")
    a=parent.index('let generation=0;async function refresh(){')
    b=parent.index('if(g!==generation)return;',a)
    parent=parent[:a]+"let generation=0;async function refresh(force=false){const g=++generation;const [m,w]=await window.ksIrinoForecast(id,force);"+parent[b:]
    parent=edit(parent,"$('refreshBtn').addEventListener('click',()=>{frame.src=frame.src.split('&_refresh=')[0]+'&_refresh='+Date.now();refresh();});refresh();setInterval(refresh,900000);","""async function refreshAll(force=false){
  try {await refresh(force);const f=frame?.contentWindow;if(typeof f?.ksRefreshHourlyForecast==='function')await f.ksRefreshHourlyForecast();}
  catch(e){set('lastUpdate','予報を取得できません');}
}
$('refreshBtn').addEventListener('click',()=>{void refreshAll(true);});void refreshAll();setInterval(()=>void refreshAll(),900000);""")
    adapter=src['shimanto/hourly/adapter.js'].decode()
    a=adapter.index('await Promise.allSettled([get(')
    b=adapter.index(');if(m.status',a)+1
    own=adapter[a+6:b]
    adapter=adapter[:a]+'await readForecast(p)'+adapter[b:]
    adapter=edit(adapter,'async function collect(){',"""async function readForecast(p){
  let parent;
  try{if(id==='irino'&&window.parent!==window&&window.frameElement?.id==='shimanto-hourly'&&window.parent.location.origin===location.origin&&window.parent.document.body?.dataset.shimantoId===id)parent=window.parent;}catch(e){}
  if(parent)for(let i=0;i<40;i++){
    if(typeof parent.ksIrinoForecast==='function'){try{return await parent.ksIrinoForecast(id);}catch(e){break;}}
    await new Promise(r=>setTimeout(r,100));
  }
  return """+own+""";
}
async function collect(){""")
    return {ROOT:root.encode(), CHILD:child.encode(), PARENT_JS:parent.encode(), CHILD_JS:adapter.encode()}

if __name__=='__main__':
    base,out=map(Path,sys.argv[1:3])
    result=transform({k:(base/k).read_bytes() for k in BASE})
    for k,v in result.items():
        f=out/k;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(v)

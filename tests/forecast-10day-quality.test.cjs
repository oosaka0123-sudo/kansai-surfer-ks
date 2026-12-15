const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),src=fs.readFileSync(path.join(root,'forecast-10day/app.js'),'utf8');
const {patch,menuLink,card}=require('../scripts/patch-home-forecast10-link.cjs');
const beach={};new Function('globalThis',fs.readFileSync(path.join(root,'isonoura-beach-wave.js'),'utf8'))(beach);
function harness(fail=false){
 const elements=new Map(),storage=new Map(),calls=[];
 const document={getElementById(id){if(!elements.has(id))elements.set(id,{value:'rating',innerHTML:'',textContent:'',setAttribute(){},addEventListener(){},classList:{toggle(){}}});return elements.get(id)}};
 const sessionStorage={getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)};
 const days=Array.from({length:10},(_,i)=>new Date(Date.now()+9*3600000+i*86400000).toISOString().slice(0,10));
 function payload(n,marine){const time=days.slice(0,n).flatMap(d=>Array.from({length:13},(_,i)=>d+'T'+String(i+5).padStart(2,'0')+':00')),arr=x=>time.map(()=>x);return {hourly:marine?{time,wave_height:arr(1.2),wave_period:arr(9),wave_direction:arr(190),swell_wave_height:arr(1.1),swell_wave_period:arr(9),swell_wave_direction:arr(190)}:{time,wind_speed_10m:arr(2),wind_direction_10m:arr(270),weather_code:arr(2)}}}
 const fetch=async u=>{calls.push(u);let data;if(u.startsWith('/data/')){const s=u.match(/spot_([a-z]+)\.json/)[1];data={spot:s,updated_at:new Date().toISOString(),marine:payload(7,true),weather:payload(7,false)}}else{if(fail)throw Error('offline');data=payload(10,u.includes('/marine?'))}return {ok:true,json:async()=>data}};
 const code=src.replace(/draw\(\);load\(false\);\s*$/,'');
 const api=new Function('window','document','sessionStorage','fetch',code+'\nreturn {load,records,SPOTS,forecastUrls,accepted};')(beach,document,sessionStorage,fetch);
 return {...api,calls,storage,elements};
}
test('auto extension and Takahama distinct marine coordinates',async()=>{const h=harness();await h.load();assert.equal(h.calls.filter(u=>u.startsWith('/data/')).length,9);assert.equal(h.calls.filter(u=>u.startsWith('https:')).length,18);assert(h.calls.some(u=>u.includes('/marine?latitude=35.65&longitude=135.45&')));assert(h.calls.some(u=>u.includes('/forecast?latitude=35.49133&longitude=135.55782&')));assert.equal(h.records.size,9);for(const x of h.records.values())assert.equal(x.rows.filter(r=>r.judgment).length,10);assert.match(h.elements.get('status').textContent,/90\/90/);assert.equal(h.storage.size,9)});
test('provider failure preserves saved seven days without invented values',async()=>{const h=harness(true);await h.load();for(const x of h.records.values()){assert.equal(x.rows.filter(r=>r.judgment).length,7);assert(x.rows.slice(7).every(r=>r.max===null&&r.speed===null&&r.judgment===null));}assert.match(h.elements.get('status').textContent,/63\/90/)});
test('homepage exactly two reversible additions; refuses changed markers',()=>{const s='<div id="mobileMenu"><div class="mm-section">メインメニュー</div></div><div id="bestSpotContainer"></div><!-- ============ ALL SPOTS ============ -->';const a=patch(s);assert.equal(a.replace(menuLink,'').replace(card,''),s);assert.equal(patch(a),a);assert.throws(()=>patch(s.replace('ALL SPOTS','changed')));assert.throws(()=>patch(s+'<a href="/forecast-10day/">old</a>'))});

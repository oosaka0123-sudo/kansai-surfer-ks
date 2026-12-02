'use strict';
// Independent PC collector; never imports to the official schedule archive.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {freezeRow,validateSnapshot}=require('./forecast-accuracy-audit.cjs');
const spots=['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto'];
const fields=['hour_jst','offshore_model_hs_m','period_s','wave_dir_deg','wind_ms','wind_dir_deg'];
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const jst=ms=>new Date(ms+32400000).toISOString();
const date=ms=>jst(ms+86400000).slice(0,10);
function windowOK(ms){const hhmm=jst(ms).slice(11,16);return hhmm>='19:30'&&hhmm<='22:00'}
async function read(s,fetcher){const url='https://kansai.rss7.net/data/spot_'+s+'.json';
 const r=await fetcher(url,{cache:'no-store',redirect:'error',signal:AbortSignal.timeout(12000)});
 assert(r.ok,'HTTP '+r.status+' '+s);const b=Buffer.from(await r.arrayBuffer());assert(b.length<=4194304,'oversized '+s);
 return {j:JSON.parse(b.toString('utf8')),hash:sha(b)};
}
async function collect(now,fetcher=fetch){
 const start=await Promise.all(spots.map(s=>read(s,fetcher)));const target=date(now);
 const rows=start.map(({j},i)=>{for(const d of [j.marine,j.weather])assert(d?.timezone==='Asia/Tokyo'&&d.utc_offset_seconds===32400,'timezone');
 const row=freezeRow(spots[i],j,now,target);assert(row.values.every(v=>v.slice(1).every(Number.isFinite)),'missing field '+spots[i]);return row});
 const ts=rows.map(r=>Date.parse(r.issued.replace(' ','T')+'+09:00'));assert(Math.max(...ts)-Math.min(...ts)<=120000,'mixed update cohort');
 const end=await Promise.all(spots.map(s=>read(s,fetcher)));assert(end.every((x,i)=>x.hash===start[i].hash),'source changed during capture');
 const snapshot=validateSnapshot({schema:1,captured_at:new Date(now).toISOString(),valid_jst:target,fields,rows,missing:[]});
 return {snapshot,source_sha256:Object.fromEntries(spots.map((s,i)=>[s,start[i].hash]))};
}
function store(dir,data,now,ended){
 assert(windowOK(now)&&windowOK(ended)&&date(now)===date(ended)&&ended>=now&&ended-now<=120000,'outside window or duration');
 assert(data.snapshot.valid_jst===date(now)&&Date.parse(data.snapshot.captured_at)===now,'capture mismatch');
 const record={schema:1,provenance:'pc03_https_candidate',completed_at:new Date(ended).toISOString(),
 snapshot_sha256:sha(JSON.stringify(data.snapshot)),source_sha256:data.source_sha256,snapshot:data.snapshot};
 const final=path.join(dir,'candidate-'+date(now)+'.json'),tmp=path.join(dir,'.tmp-'+crypto.randomUUID());
 let fd;try{fd=fs.openSync(tmp,'wx',0o600);fs.writeFileSync(fd,JSON.stringify(record)+'\n');fs.fsyncSync(fd);fs.closeSync(fd);fd=undefined;fs.linkSync(tmp,final)}
 finally{if(fd!==undefined)fs.closeSync(fd);try{fs.unlinkSync(tmp)}catch(e){if(e.code!=='ENOENT')throw e}}
 return final;
}
async function main(){const [mode,dir]=process.argv.slice(2),now=Date.now();
 assert(mode==='inspect'||mode==='capture','inspect | capture PRIVATE_DIRECTORY');
 if(mode==='capture'){assert(windowOK(now),'outside evening window');assert(dir&&fs.statSync(dir).isDirectory(),'archive directory required');
 const p=path.join(dir,'candidate-'+date(now)+'.json');if(fs.existsSync(p)){const prior=JSON.parse(fs.readFileSync(p,'utf8'));assert(prior.provenance==='pc03_https_candidate'&&prior.snapshot.valid_jst===date(now)&&sha(JSON.stringify(prior.snapshot))===prior.snapshot_sha256,'invalid existing record');console.log('existing candidate retained '+date(now));return}}
 const data=await collect(now);if(mode==='capture')store(dir,data,now,Date.now());
 console.log(JSON.stringify({mode,provenance:'pc03_https_candidate',captured_at:data.snapshot.captured_at,valid_jst:data.snapshot.valid_jst,spots:data.snapshot.rows.length,hours:data.snapshot.rows.reduce((n,r)=>n+r.values.length,0),missing:0,saved:mode==='capture'}));
}
if(require.main===module)main().catch(e=>{console.error(e.message);process.exitCode=1});
module.exports={windowOK,collect,store};

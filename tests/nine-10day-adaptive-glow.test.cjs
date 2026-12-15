'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('fs'),path=require('path'),vm=require('vm');
const root=path.resolve(__dirname,'..');
for(const name of ['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto']){
 test(name+' shares adaptive 2-3m wave scale, fixed wind and scoped glow',()=>{
  const s=fs.readFileSync(path.join(root,name+'.html'),'utf8').replace(/\r\n/g,'\n');
  const script=[...s.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]).find(x=>x.includes('function track(kind,value,max,text)'));
  new vm.Script(script);
  const track=vm.runInNewContext('('+script.match(/function track\(kind,value,max,text\)\{[\s\S]*?\n    \}/)[0]+')');
  const calc=vm.runInNewContext('(rows)=>{'+script.match(/var maxWave=[\s\S]*?\n      var maxWind=10\.0;/)[0]+'return maxWave;}');
  for(const [vals,expected] of [[[.2,.7],2],[[2],2],[[2.1,2.5,2.6],2.6],[[.2,.3,.5,.7,2.6,.8,.5,.3,.4,.2],2.6],[[3],3],[[4.5,2.6],3],[[null,NaN,Infinity],2],[[],2]]){
   const max=calc(vals.map(max=>({max})));assert.equal(max,expected);
   for(const v of vals.filter(Number.isFinite)){const html=track('wave',v,max,String(v));assert.ok(html.includes('--ks10-fill:'+Math.min(100,100*v/max).toFixed(1)+'%'));assert.equal(html.includes('ks10-over'),v>3);assert.ok(html.includes('>'+v+'</span>'));}
  }
  assert.equal(track('wind',11,10,'11').includes('ks10-over'),true);assert.equal(track('wind',10,10,'10').includes('ks10-over'),false);assert.ok(!track('wave',null,2,'').includes('ks10-fill'));
  assert.match(s,/#ks10-forecast \.ks10-wave\{[^}]*box-shadow:[^}]*#19d1ed85/);
  assert.match(s,/#ks10-forecast \.ks10-wind\{[^}]*box-shadow:[^}]*#ffa82685/);
  assert.match(s,/#ks10-forecast \.ks10-fill\.ks10-over\{[^}]*#EF4444[^}]*box-shadow:/);
  assert.ok(s.includes('#ks10-forecast .ks10-fill[style*="--ks10-fill:0.0%"]{box-shadow:none}'));
 });
}

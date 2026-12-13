// Isolated fixture: actual chart markup/script, no adapters, API calls, or site writes.
// CHROMIUM=/path/to/browser node --test tests/kansai-hourly-fixed-chart.test.cjs
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const {pathToFileURL} = require("node:url");
const {test} = require("node:test");

const repo = path.resolve(__dirname, "..");
const read = f => fs.readFileSync(path.join(repo,f),"utf8");
const spots = ["hakuto","hamadutu","ikumi","irago","isonoura","komatsu","kounohama","shizunami","takahama"];
const apps = [...spots.map(s => s+"-hourly/app.js"),"shimane/hourly/app.js","shimanto/hourly/app.js"];
test("all 11 app scripts parse and share the same fixed chart renderer", () => {
  let first;
  for (const f of apps) {
    const content=read(f).replace(/\r\n/g,"\n");
    new vm.Script(content,{filename:f});
    const block=content.match(/const WAVE_CAP_M=3[\s\S]+?(?=\nfunction compactSvgAdd)/)?.[0];
    assert.ok(block,f);
    first??=block;
    assert.equal(block,first,f);
    assert.match(content,/renderFixedWaveWind\(slots,-1,false\)/);
    assert.match(content,/escapeHtml\(chartWave\(s\)\?\.label/);
    assert.match(content,/escapeHtml\(chartWind\(s\)\?\.label/);
  }
});

const chrome = [process.env.CHROMIUM,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"].find(p=>p&&fs.existsSync(p));
const fixturePayload = "(" + function () {
  const values=[0.2,"1.0","2.0","3.0","3.1","5.0",null,"3.137","",0,"3.01"];
  const winds=[0,5,10,15,"16.271",null,"","18.25",undefined,2,4];
  window.KANTO_FORECAST_DATA={
    wave_metric_label:"沖合モデル波高",
    model_notice:"現地の砕波サイズではありません。",
    hourly:Array.from({length:72},(_,i)=>{
      const day=Math.floor(i/24), hour=i%24;
      const date=new Date(Date.now()+(day*24+9)*3600000).toISOString().slice(0,10);
      return {time:date+"T"+String(hour).padStart(2,"0")+":00:00+09:00",
        wave_height_m:day<2?values[hour-4]:null,
        wind_speed_ms:day<2?winds[hour-4]:null,period_s:7,precipitation_1h_mm:day<2?2:null};
    })
  };
} + ")();";
const browserAssertions = "(" + async function () {
  const q=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)];
  const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]));};
  const ok=(condition,msg)=>{if(!condition)throw Error(msg);};
  const delay=()=>new Promise(r=>setTimeout(r,140));
  const getBar=v=>q('[data-wave-value="'+v+'"]');
  const getWind=v=>q('[data-wind-value="'+v+'"]');
  const tick=()=>all('[data-fixed-wave-wind-axis] text').map(e=>e.textContent);
  const styleY=e=>Number(e.getAttribute("y"));
  const a="[data-fixed-wave-wind-axis]", sc="[data-chart-scroll]";
  try {
    await delay();
    eq(tick(),["m","m/s","0.0","0","0.5","1.0","5","1.5","2.0","10","2.5","3.0","15"]);
    eq(q("[data-wave-over-legend]").textContent,"3m超過");
    eq(q("[data-wave-label]").textContent,"沖合モデル波高(m)");
    ok(q("[data-forecast-note]").textContent.includes("現地の砕波"),"model notice");
    for(const [v,delta] of [["0.2",0.2],["1.0",1],["2.0",2],["3.0",3],["3.01",3],["3.1",3],["5.0",3],["3.137",3],["0",0]]){
      const el=getBar(v);ok(el,"missing "+v);
      ok(Math.abs(Number(el.getAttribute("height"))-142*delta/3)<1e-6,"wrong height "+v);
      eq(el.querySelector("title").textContent,v+"m");
      eq(el.getAttribute("fill")==="#EF4444",Number(v)>3);
    }
    ok(!getBar("")&&!getBar("null")&&!getWind("")&&!getWind("null"),"missing converted to zero");
    eq(getWind("15").getAttribute("cy"),getWind("16.271").getAttribute("cy"));
    eq(Number(getWind("0").getAttribute("cy")),184);
    eq(getWind("16.271").querySelector("title").textContent,"16.271m/s");
    ok(all("[data-wind-line]").length===2,"wind path joins missing samples");
    const raw=all("[data-grid] .value").map(x=>x.textContent);
    for(const v of ["3.137","16.271","5.0","--"])ok(raw.includes(v),"readout "+v);
    const fixedLeft=q(a).getBoundingClientRect().left;
    const screenY=(el,y)=>new DOMPoint(0,Number(y)).matrixTransform(el.getScreenCTM()).y;
    const gridLines=all('[data-chart] line[stroke-dasharray="3 5"]');
    for(const tickY of all(a+" text").slice(2)){
      const val=tickY.getAttribute("y"), plotY=gridLines.find(el=>el.getAttribute("y1")===val);
      ok(plotY,"missing grid line for "+tickY.textContent);
      ok(Math.abs(screenY(tickY,val)-screenY(plotY,val))<.1,"axis/grid Y offset "+[screenY(tickY,val),screenY(plotY,val),q(a).getBoundingClientRect().height,q('[data-chart]').getBoundingClientRect().height].join(","));
    }
    q(sc).scrollLeft=120;
    q(sc).dispatchEvent(new Event("scroll"));
    await delay();
    ok(q(sc).scrollLeft>0,"graph did not scroll");
    eq(q(a).getBoundingClientRect().left,fixedLeft);
    eq(q("[data-scroll]").scrollLeft,q(sc).scrollLeft);
    eq(q("[data-rain-scroll]").scrollLeft,q(sc).scrollLeft);
    const bar=getBar("3.1"), bounds=bar.getBoundingClientRect();
    q("[data-chart]").dispatchEvent(new MouseEvent("click",{clientX:bounds.left+bounds.width/2,bubbles:true}));
    eq(q("[data-grid] [aria-current=time]").getAttribute("data-compact-index"),"4");
    q("[data-chart]").dispatchEvent(new MouseEvent("click",{clientX:fixedLeft+5,bubbles:true}));
    eq(q("[data-grid] [aria-current=time]").getAttribute("data-compact-index"),"4");
    q('[data-compact-day="1"]').click();await delay();
    eq(q('[data-compact-day="1"]').getAttribute("aria-pressed"),"true");
    eq(styleY(getBar("3.1")),42);
    q('[data-compact-day="2"]').click();await delay();
    eq(q('[data-compact-day="2"]').getAttribute("aria-pressed"),"true");
    eq(all("[data-wave-value],[data-wind-value]").length,0);
    eq(tick().slice(-2),["3.0","15"]);
    eq(q(a).getBoundingClientRect().left,fixedLeft);
    const empty=q("[data-chart-empty]");
    ok(!empty.hidden&&getComputedStyle(empty).display!=="none","missing state hidden");
    const range=document.createRange(); range.selectNodeContents(empty);
    const er=range.getBoundingClientRect(),ar=q(a).getBoundingClientRect(),wr=empty.getBoundingClientRect();
    ok(er.width>0&&er.left>=ar.right&&er.right<=wr.right,"empty text overlaps axis or is clipped");
    ok(Math.abs((er.left+er.right)/2-(wr.left+wr.right)/2)<1,"empty text not centered");
    parent.postMessage("PASS width="+innerWidth,"*");
  } catch (e) { parent.postMessage("FAIL: "+e.stack,"*"); }
} + ")();";
const frames=[
  ["isonoura-hourly/index.html","isonoura-hourly/styles.css","isonoura-hourly/app.js"],
  ["shimane/hourly/hane.html","shimane/hourly/styles.css","shimane/hourly/app.js"],
  ["shimane/hourly/hane.html","shimane/hourly/styles.css","shimanto/hourly/app.js"]
];
for(const [html,css,app] of frames)for(const w of [320,390])test(app+" rendered at "+w+"px", {skip:!chrome},()=>{
  const d=fs.mkdtempSync(path.join(os.tmpdir(),"ks-chart-test-"));
  try {
    const source=read(html).replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi,"")
      .replace(/<link[^>]*rel="stylesheet"[^>]*>/i,"<style>"+read(css).replace(/@import[^;]+;/g,"")+"</style>")
      .replace("</body>","<script>"+fixturePayload+"</script><script src='app.js'></script><script>"+browserAssertions+"</script></body>");
    fs.writeFileSync(path.join(d,"app.js"),read(app));
    fs.writeFileSync(path.join(d,"frame.html"),source);
    fs.writeFileSync(path.join(d,"page.html"),'<!doctype html><meta charset="utf-8"><output>WAITING</output><script>addEventListener("message",e=>{document.querySelector("output").textContent=e.data})</script><iframe style="width:'+w+'px;height:1000px;border:0" src="frame.html"></iframe>');
    const r=spawnSync(chrome,["--headless=new","--no-sandbox","--disable-gpu","--disable-background-networking",
      "--allow-file-access-from-files","--virtual-time-budget=5000","--dump-dom","--user-data-dir="+path.join(d,"profile"),pathToFileURL(path.join(d,"page.html")).href],
      {encoding:"utf8",timeout:30000,windowsHide:true});
    assert.equal(r.error,undefined);
    assert.equal(r.status,0,r.stderr);
    assert.ok(r.stdout.includes("<output>PASS width="+w+"</output>"),r.stdout);
  }finally{
    try {fs.rmSync(d,{recursive:true,force:true,maxRetries:3});} catch {}
  }
});

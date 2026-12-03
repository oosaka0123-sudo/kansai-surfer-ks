const assert = require('node:assert/strict');
const fs = require('node:fs');
const src = fs.readFileSync('scroll-motion/ks-scroll.js','utf8');
const puppeteer = require(process.argv[2]);
(async()=>{
 const browser = await puppeteer.launch({headless:true,executablePath:process.argv[3],args:['--no-sandbox','--disable-gpu']});
 try {
  for(const width of [390,1440]){
   const p=await browser.newPage(); await p.setViewport({width,height:800});
   await p.setContent('<style>body{margin:0}.spacer{height:1000px}.blog-card{height:100px;background:#ddd;margin:12px}.reveal{animation:existing 1s}@keyframes existing{to{opacity:1}}</style><div class="spacer"></div><div class="blog-card" id="a">Card</div><div class="blog-card" id="b">Card</div><div class="spacer"></div>');
   await p.addStyleTag({path:'scroll-motion/ks-scroll.css'}); await p.addScriptTag({content:src});
   assert.equal(await p.$eval('#ks-scroll-progress',e=>getComputedStyle(e).height),'3px');
   assert.equal(await p.$eval('#a',e=>getComputedStyle(e).opacity),'1');
   await p.evaluate(()=>scrollTo(0,900)); await new Promise(r=>setTimeout(r,180));
   const a=await p.$eval('#a',e=>e.getAnimations().length); assert.ok(a>0);
   await new Promise(r=>setTimeout(r,1000)); assert.equal(await p.$eval('#a',e=>getComputedStyle(e).opacity),'1');
   await p.evaluate(()=>scrollTo(0,0)); await new Promise(r=>setTimeout(r,120)); await p.evaluate(()=>scrollTo(0,900)); await new Promise(r=>setTimeout(r,180)); assert.equal(await p.$eval('#a',e=>e.getAnimations().length),0);
   await p.evaluate(()=>scrollTo(0,document.body.scrollHeight)); await new Promise(r=>setTimeout(r,220)); assert.equal(await p.$eval('#ks-scroll-progress',e=>e.style.transform),'scaleX(1)');
   await p.close();
   console.log('PASS viewport',width);
  }
  const d=await browser.newPage(); await d.setViewport({width:390,height:800});
  await d.setContent('<div style="height:1200px"></div><div id="allSpotsGrid"></div><div style="height:1000px"></div>');
  await d.addStyleTag({path:'scroll-motion/ks-scroll.css'}); await d.addScriptTag({content:src});
  await d.evaluate(()=>{document.querySelector('#allSpotsGrid').innerHTML='<a class="spot-mini" style="display:block;height:100px" href="#a">Wave A</a><a class="spot-mini" style="display:block;height:100px" href="#b">Wave B</a>'});
  await new Promise(r=>setTimeout(r,120)); await d.evaluate(()=>scrollTo(0,950)); await new Promise(r=>setTimeout(r,160));
  const actual=await d.$$eval('.spot-mini',es=>es.map(e=>e.getAnimations().map(a=>({duration:a.effect.getTiming().duration,frames:a.effect.getKeyframes()}))));
  assert.ok(actual.every(a=>a.length===1 && a[0].duration===500 && a[0].frames[0].translate==='0px 15px'));
  await new Promise(r=>setTimeout(r,900)); await d.evaluate(()=>scrollTo(0,0)); await new Promise(r=>setTimeout(r,120)); await d.evaluate(()=>scrollTo(0,950)); await new Promise(r=>setTimeout(r,160));
  assert.ok(await d.$$eval('.spot-mini',es=>es.every(e=>e.getAnimations().length===0))); await d.close(); console.log('PASS dynamically added wave cards and once-only animation');
  const p=await browser.newPage(); await p.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);
  await p.setContent('<div style="height:1200px"></div><div class="blog-card" style="height:200px">Card</div>'); await p.addStyleTag({path:'scroll-motion/ks-scroll.css'}); await p.addScriptTag({content:src});
  await p.evaluate(()=>scrollTo(0,1200)); await new Promise(r=>setTimeout(r,100)); assert.equal(await p.$eval('.blog-card',e=>e.getAnimations().length),0); assert.equal(await p.$eval('#ks-scroll-progress',e=>getComputedStyle(e).transitionDuration),'0s'); console.log('PASS reduced motion');
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});

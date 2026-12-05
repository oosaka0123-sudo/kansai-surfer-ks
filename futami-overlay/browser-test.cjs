const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const puppeteer=require('puppeteer-core');
const [mode,stage]=process.argv.slice(2), site='https://kansai.rss7.net';
const assetDir=path.resolve('futami-overlay/assets/futami-overlay');
const type={'.mp4':'video/mp4','.jpg':'image/jpeg','.js':'text/javascript','.css':'text/css'};
(async()=>{
 const browser=await puppeteer.launch({executablePath:process.env.CHROME_BIN||'/usr/bin/google-chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']});
 try{
 for(const width of [320,390,1440]){
  const page=await browser.newPage(); page.on('pageerror',e=>console.log('pageerror',e.message)); page.on('requestfailed',r=>{if(r.url().includes('futami-overlay'))console.log('media request failed',r.url(),r.failure())}); await page.setViewport({width,height:width===1440?900:800});
  await page.setBypassServiceWorker(true); await page.setCacheEnabled(false);
  await page.evaluateOnNewDocument(()=>{window.ksEnded=[];document.addEventListener('ended',e=>{if(e.target.matches('.ks-futami-video'))window.ksEnded.push(e.target.currentSrc)},true)});
  if(mode==='preview'){
   await page.setRequestInterception(true);
   page.on('request',req=>{
    const u=new URL(req.url()); let f;
    if(u.origin===site&&u.pathname==='/futami.html')f=stage;
    else if(u.origin===site&&u.pathname.startsWith('/assets/futami-overlay/'))f=path.join(assetDir,path.basename(u.pathname));
    if(!f)return req.continue().catch(()=>{});
    if(!fs.existsSync(f))return req.respond({status:404}).catch(()=>{});
    const buf=fs.readFileSync(f), mime=type[path.extname(f)]||'text/html; charset=utf-8';
    const range=req.headers().range?.match(/^bytes=(\d+)-(\d*)$/);
    if(range){const s=Number(range[1]),e=range[2]?Math.min(Number(range[2]),buf.length-1):buf.length-1;if(s>e)return req.respond({status:416,headers:{'content-range':'bytes */'+buf.length}}).catch(()=>{});return req.respond({status:206,contentType:mime,headers:{'content-range':'bytes '+s+'-'+e+'/'+buf.length,'accept-ranges':'bytes'},body:buf.subarray(s,e+1)}).catch(()=>{});}
    return req.respond({status:200,contentType:mime,headers:{'accept-ranges':'bytes'},body:buf}).catch(()=>{});
   });
  }
  await page.goto(site+'/futami.html?overlay-test='+Date.now(),{waitUntil:'domcontentloaded',timeout:45000});
  await page.waitForFunction(()=>document.body.classList.contains('ks-futami-ready'),{timeout:15000});
  const dims=await page.evaluate(()=>({h:document.querySelector('.ks-futami-hero').getBoundingClientRect().height,w:document.documentElement.scrollWidth,vw:innerWidth,menu:!!document.querySelector('#mobileMenu'),forecast:!!document.querySelector('#shimanto-hourly-section'),map:!!document.querySelector('#shimanto-location-map'),windy:!!document.querySelector('#futami-windy'),links:document.querySelectorAll('#mobileMenu a').length}));
  assert.ok(dims.h>=790||width===1440&&dims.h>=890,JSON.stringify(dims)); assert.ok(dims.w<=dims.vw+2,JSON.stringify(dims));assert.ok(dims.menu&&dims.forecast&&dims.map&&dims.windy&&dims.links>8);
  await page.waitForFunction(()=>{const v=document.querySelector('.ks-futami-video.is-current');return v&&v.currentTime>.2&&v.playbackRate===.5&&v.muted&&v.currentSrc.includes('24061.mp4')},{timeout:20000}).catch(async e=>{console.log('media diagnostic',await page.evaluate(()=>[...document.querySelectorAll('.ks-futami-video')].map(v=>({src:v.currentSrc,paused:v.paused,ready:v.readyState,network:v.networkState,time:v.currentTime,rate:v.playbackRate,error:v.error?.message,cls:v.className}))));throw e;});
  if(width===390){
   await page.click('.ks-futami-controls button');await page.waitForFunction(()=>[...document.querySelectorAll('.ks-futami-video')].every(v=>v.paused));
   await page.click('.ks-futami-controls button');await page.waitForFunction(()=>!document.querySelector('.ks-futami-video.is-current').paused);
   await page.waitForFunction(()=>document.querySelector('.ks-futami-video.is-current')?.currentSrc.includes('24055.mp4'),{timeout:30000});
   await page.waitForFunction(()=>window.ksEnded.some(x=>x.includes('24055.mp4'))&&document.querySelector('.ks-futami-video.is-current')?.currentSrc.includes('24061.mp4'),{timeout:15000});
   assert.deepEqual((await page.evaluate(()=>window.ksEnded.map(s=>s.split('/').pop()))).slice(0,2),['24061.mp4','24055.mp4']);
  }
  await page.click('#hamburger');await page.waitForFunction(()=>document.body.classList.contains('ks-futami-menu-open')&&document.activeElement.classList.contains('ks-futami-close'));
  assert.ok(await page.evaluate(()=>document.documentElement.style.overflow==='hidden'&&document.querySelector('#mobileMenu').getBoundingClientRect().height>=innerHeight-2));
  await page.keyboard.press('Escape');await page.waitForFunction(()=>!document.body.classList.contains('ks-futami-menu-open')&&document.activeElement.id==='hamburger');
  await page.emulateMediaFeatures([{name:'prefers-reduced-motion',value:'reduce'}]);await page.waitForFunction(()=>[...document.querySelectorAll('.ks-futami-video')].every(v=>v.paused));
  console.log(mode,width,'PASS');await page.close();
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

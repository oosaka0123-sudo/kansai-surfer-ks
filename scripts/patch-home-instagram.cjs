'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const START='<!-- ============ LATEST INSTAGRAM ============ -->';
const END='<!-- ============ LATEST ARTICLES ============ -->';
const BLOCK="<!-- ============ LATEST INSTAGRAM ============ -->\n<section class=\"main-forecast-section\" id=\"ks-home-instagram\" aria-labelledby=\"ks-home-instagram-heading\">\n<style>\n#ks-home-instagram .section-title{font-size:clamp(1.25rem,4.5vw,1.8rem);gap:10px}\n#ks-home-instagram .ks-ig-card{max-width:540px;margin:0 auto;text-align:center}\n#ks-home-instagram .ks-ig-fallback{display:block;padding:20px 14px;border:1px solid var(--line);color:var(--cream);text-decoration:none}\n#ks-home-instagram .ks-ig-fallback strong{display:block;margin-bottom:6px;font-size:1.1rem}\n#ks-home-instagram .ks-ig-fallback small{display:block;color:var(--cream-soft)}\n#ks-home-instagram .ks-ig-fallback:hover{border-color:var(--coral)}\n#ks-home-instagram .ks-ig-embed{width:100%;overflow:hidden;margin-top:12px}\n#ks-home-instagram .instagram-media{min-width:0!important;max-width:100%!important;width:100%!important;margin:0 auto!important}\nbody.ks-instagram-in-view .floating-line{visibility:hidden!important;pointer-events:none!important}\n</style>\n<h2 class=\"section-title\" id=\"ks-home-instagram-heading\"><i class=\"fa-brands fa-instagram ico\" aria-hidden=\"true\"></i>関西サーファー Instagram</h2>\n<div class=\"ks-ig-card\">\n<a class=\"ks-ig-fallback\" href=\"https://www.instagram.com/kansaisurfer.ks/\" target=\"_blank\" rel=\"noopener noreferrer\"><strong>@kansaisurfer.ks</strong><small>最新の波情報・投稿を公式Instagramで見る →</small></a>\n<div class=\"ks-ig-embed\" id=\"ks-ig-current\" hidden></div>\n</div>\n<script>\n(()=>{\n'use strict';\nconst section=document.getElementById('ks-home-instagram'),host=document.getElementById('ks-ig-current');\nif(!section||!host)return;\nconst permalink=/^https:\\/\\/www\\.instagram\\.com\\/(p|reel)\\/[A-Za-z0-9_-]{5,32}\\/$/;\nconst valid=(x,now)=>{if(!x||x.account!=='kansaisurfer.ks'||typeof x.permalink!=='string'||!permalink.test(x.permalink))return false;const checked=Date.parse(x.checked_at),published=Date.parse(x.published_at);return Number.isFinite(checked)&&Number.isFinite(published)&&published<=checked&&checked<=now&&now-checked<24*60*60*1000;};\nlet requested=false,expires=0;\nfunction clear(){host.hidden=true;host.replaceChildren();expires=0;}\nfunction expire(){if(expires&&Date.now()>=expires){clear();requested=false;}}\nasync function load(){\nexpire();if(requested)return;requested=true;\ntry{\nconst r=await fetch('/data/ks-instagram-latest.json',{cache:'no-store',credentials:'same-origin',signal:AbortSignal.timeout(5000)});\nif(!r.ok||!r.headers.get('content-type')?.includes('json'))return;\nconst x=await r.json();if(!valid(x,Date.now()))return;\nexpires=Date.parse(x.checked_at)+24*60*60*1000;\nconst quote=document.createElement('blockquote');quote.className='instagram-media';quote.setAttribute('data-instgrm-permalink',x.permalink);quote.setAttribute('data-instgrm-version','14');\nconst link=document.createElement('a');link.href=x.permalink;link.textContent='Instagramでこの投稿を見る';link.target='_blank';link.rel='noopener noreferrer';quote.append(link);host.replaceChildren(quote);host.hidden=false;\nif(window.instgrm?.Embeds){window.instgrm.Embeds.process();return;}\nconst old=document.querySelector('script[src=\"https://www.instagram.com/embed.js\"]');if(old)return;\nconst script=document.createElement('script');script.src='https://www.instagram.com/embed.js';script.async=true;script.onerror=clear;document.head.append(script);\n}catch{clear();}\n}\nfunction visibility(){const rect=section.getBoundingClientRect();const visible=rect.top<window.innerHeight&&rect.bottom>0;document.body.classList.toggle('ks-instagram-in-view',visible);if(visible)load();}\nif('IntersectionObserver'in window){new IntersectionObserver(visibility,{threshold:0}).observe(section);}\nelse{window.addEventListener('scroll',visibility,{passive:true});window.addEventListener('resize',visibility,{passive:true});}\nvisibility();window.addEventListener('pageshow',visibility);document.addEventListener('visibilitychange',()=>{if(!document.hidden){expire();visibility();}});setInterval(expire,60000);\n})();\n</script>\n</section>\n\n";
function patch(source){
  assert.equal(source.split(START).length,2,'Missing/duplicate Instagram marker');
  assert.equal(source.split(END).length,2,'Missing/duplicate articles marker');
  const start=source.indexOf(START),stop=source.indexOf(END);
  assert.ok(start<stop,'Unexpected marker order');
  const prior=source.slice(start,stop);
  assert.match(prior,/id="ks-home-instagram"/);
  assert.equal((prior.match(/<\/section>/g)||[]).length,1);
  assert.match(prior,/https:\/\/www\.instagram\.com\//);
  const replacement=source.includes('\r\n')?BLOCK.replace(/\n/g,'\r\n'):BLOCK;
  const updated=source.slice(0,start)+replacement+source.slice(stop);
  assert.equal(updated.slice(0,start),source.slice(0,start));
  assert.equal(updated.slice(start+replacement.length),source.slice(stop));
  return updated;
}
if(require.main===module){
  if(process.argv[2]==='--self-test'){
    const old=START+'\n<section id="ks-home-instagram"><iframe src="https://www.instagram.com/p/old/embed/"></iframe></section>\n\n'+END;
    for(const nl of ['\n','\r\n']){
      const sample=('before\n'+old+'\nafter').replace(/\n/g,nl);
      const out=patch(sample);
      assert.ok(out.startsWith('before'+nl)&&out.endsWith(END+nl+'after'));
      assert.ok(!out.includes('/p/old/'));assert.equal(patch(out),out);
      assert.ok(out.includes('ks-instagram-in-view')&&out.includes('/data/ks-instagram-latest.json'));
    }
    assert.throws(()=>patch(old+END));console.log('PASS: scoped replacement, idempotence, LF/CRLF, stale embed removal');
  }else{
    const [input,output]=process.argv.slice(2);
    assert.ok(input&&output&&require('node:path').resolve(input)!==require('node:path').resolve(output));
    const bytes=fs.readFileSync(input),source=bytes.toString('utf8');assert.ok(Buffer.from(source).equals(bytes));
    fs.writeFileSync(output,patch(source),{flag:'wx'});console.log('PASS: changed Instagram block only');
  }
}
module.exports={patch};

'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const START='<!-- ============ LATEST INSTAGRAM ============ -->';
const END='<!-- ============ LATEST ARTICLES ============ -->';
const BLOCK=String.raw`<!-- ============ LATEST INSTAGRAM ============ -->
<div aria-hidden="true" style="height:0;margin:0;padding:0;overflow:hidden"></div>
<section hidden class="main-forecast-section" id="ks-home-instagram" aria-labelledby="ks-home-instagram-heading">
<style>
#ks-home-instagram[hidden]{display:none!important}
#ks-home-instagram .ks-ig-card{max-width:440px;margin:auto;border:1px solid var(--line,#355065);border-radius:18px;overflow:hidden;background:#102b40;color:#fff}
#ks-home-instagram a{color:inherit;text-decoration:none;display:block}
#ks-home-instagram a:focus-visible{outline:3px solid #ff987d;outline-offset:-4px}
#ks-home-instagram .ks-ig-bar{display:flex;align-items:center;justify-content:space-between;padding:16px;font-size:14px}
#ks-home-instagram img{display:block;width:100%;object-fit:contain;aspect-ratio:4/5;background:#081c2d}
#ks-home-instagram .ks-ig-action{color:#ffab8c;font-weight:700}
</style>
<h2 class="section-title" id="ks-home-instagram-heading"><i class="fa-brands fa-instagram ico" aria-hidden="true"></i>関西サーファー Instagram</h2>
<div class="ks-ig-card">
<a href="https://www.instagram.com/kansaisurfer.ks/" target="_blank" rel="noopener noreferrer"><span class="ks-ig-bar"><strong>@kansaisurfer.ks</strong><span>プロフィール ↗</span></span></a>
<div class="ks-ig-slot"></div>
</div>
<script>
(()=>{
  const root=document.getElementById('ks-home-instagram');
  const slot=root.querySelector('.ks-ig-slot');
  let busy=false,visible=false,last=0;
  function valid(x,now){
    const published=Date.parse(x?.published_at),checked=Date.parse(x?.checked_at);
    return x?.account==='kansaisurfer.ks' && published<=checked && checked<=now+300000 &&
      typeof x.permalink==='string' && /^https:\/\/www\.instagram\.com\/(p|reel)\/[A-Za-z0-9_-]{5,32}\/$/.test(x.permalink) &&
      typeof x.webp==='string' && /^UklGR[A-Za-z0-9+/=]{20,199995}$/.test(x.webp);
  }
  async function refresh(){
    if(!visible||busy||document.hidden)return;
    busy=true;
    const control=new AbortController(),timer=setTimeout(()=>control.abort(),10000);
    try{
      const res=await fetch('/data/ks-instagram-latest.json',{cache:'no-cache',signal:control.signal});
      if(!res.ok)return;
      const x=await res.json();
      if(!valid(x,Date.now())||Date.parse(x.published_at)<last)return;
      const image=new Image();
      image.src='data:image/webp;base64,'+x.webp;
      image.alt='関西サーファーKSのInstagram投稿';
      await image.decode();
      const link=document.createElement('a');
      link.href=x.permalink;link.target='_blank';link.rel='noopener noreferrer';
      const bar=document.createElement('span');
      bar.className='ks-ig-bar';
      const action=document.createElement('span');
      action.className='ks-ig-action';
      action.textContent=link.href.includes('/reel/')?'リールを見る ▶':'投稿を見る ↗';
      bar.append(new Date(x.published_at).toLocaleDateString('ja-JP',{timeZone:'Asia/Tokyo'}),action);
      link.append(image,bar);
      image.addEventListener('error',()=>{
        if(slot.contains(image)){root.hidden=true;slot.replaceChildren();}
      });
      slot.replaceChildren(link);
      root.hidden=false;
      last=Date.parse(x.published_at);
    }catch{}finally{clearTimeout(timer);busy=false;}
  }
  if('IntersectionObserver' in window){
    // The hidden section has no box. Observe its zero-height sibling until a valid image is ready.
    const nearby=new Set();
    const observer=new IntersectionObserver(entries=>{
      for(const entry of entries){
        if(entry.isIntersecting)nearby.add(entry.target);
        else nearby.delete(entry.target);
      }
      const wasVisible=visible;
      visible=nearby.size>0;
      if(visible&&!wasVisible)refresh();
    },{rootMargin:'350px'});
    observer.observe(root.previousElementSibling);
    observer.observe(root);
  }else{visible=true;refresh();}
  setInterval(refresh,900000);
  document.addEventListener('visibilitychange',refresh);
})();
</script>
</section>
`;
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
      assert.ok(out.includes('<section hidden ') && out.includes('observer.observe(root.previousElementSibling)'));
      assert.ok(out.indexOf('await image.decode()')>0 && out.indexOf('root.hidden=false')>out.indexOf('slot.replaceChildren(link)'));
      assert.ok(!out.includes('/p/old/'));assert.equal(patch(out),out);
      assert.ok(!out.includes('ks-instagram-in-view')&&out.includes('/data/ks-instagram-latest.json'));
    }
    const valid=require('node:vm').runInNewContext('('+BLOCK.slice(BLOCK.indexOf('function valid'),BLOCK.indexOf('async function refresh'))+')');
    const oldCache={account:'kansaisurfer.ks',published_at:'2025-01-01T00:00:00Z',checked_at:'2025-01-02T00:00:00Z',permalink:'https://www.instagram.com/reel/Abcd123/',webp:'UklGR'+'A'.repeat(32)};
    assert.ok(valid(oldCache,Date.now()));
    for(const change of [{account:'other'},{permalink:'https://evil.invalid/'},{webp:'bad'},{checked_at:'invalid'}])assert.ok(!valid({...oldCache,...change},Date.now()));
  }else{
    const [input,output]=process.argv.slice(2);
    assert.ok(input&&output&&require('node:path').resolve(input)!==require('node:path').resolve(output));
    const bytes=fs.readFileSync(input),source=bytes.toString('utf8');assert.ok(Buffer.from(source).equals(bytes));
    fs.writeFileSync(output,patch(source),{flag:'wx'});console.log('PASS: changed Instagram block only');
  }
}
module.exports={patch};

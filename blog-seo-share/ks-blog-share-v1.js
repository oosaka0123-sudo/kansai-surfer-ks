(() => {
  'use strict';
  for(const box of document.querySelectorAll('.ks-blog-share')){
    const raw=box.dataset.ksShareUrl;
    let url;
    try{url=new URL(raw);if(url.origin!=='https://kansai.rss7.net')continue;}catch{continue;}
    const live=box.querySelector('.ks-share-status');
    const manual=box.querySelector('.ks-share-manual');
    async function copy(){
      manual.hidden=true;
      try{
        if(!navigator.clipboard?.writeText)throw Error('Clipboard unavailable');
        await navigator.clipboard.writeText(url.href);
        live.textContent='リンクをコピーしました。';
      }catch{
        manual.value=url.href;
        manual.hidden=false;
        manual.focus();
        manual.select();
        live.textContent='URLを選択しました。コピーしてください。';
      }
    }
    box.querySelector('[data-ks-copy]').addEventListener('click',copy);
    box.querySelector('[data-ks-share]').addEventListener('click',async()=>{
      live.textContent='';
      manual.hidden=true;
      if(navigator.share){
        try{
          await navigator.share({title:box.dataset.ksShareTitle,url:url.href});
          return;
        }catch(e){if(e?.name==='AbortError')return;}
      }
      await copy();
    });
  }
})();

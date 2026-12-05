/* Scoped to Futami; no changes to forecast, common scripts, or other pages. */
(()=>{'use strict';
const body=document.body,hero=document.querySelector('.ks-futami-hero');
if(body.dataset.shimantoId!=='futami'||!hero)return;
const root=new URL('.',document.currentScript.src),sources=['24061.mp4','24055.mp4'];
const videos=[...hero.querySelectorAll('video')],btn=hero.querySelector('button');
const mq=matchMedia('(prefers-reduced-motion: reduce)');
let active=0,idx=0,visible=true,manual=false,failed=new Set(),generation=0,started=false;
function ready(v,index){v.preload="auto";v.muted=true;v.defaultMuted=true;v.playsInline=true;v.defaultPlaybackRate=.5;v.playbackRate=.5;const src=new URL(sources[index],root).href;if(v.src!==src){v.src=src;v.load();}v.playbackRate=.5;}
function allowed(){return !mq.matches&&!document.hidden&&visible&&!manual&&!body.classList.contains('ks-futami-menu-open');}
function pause(){generation++;videos.forEach(v=>v.pause());}
function label(){btn.textContent=manual?'再生':'一時停止';btn.disabled=mq.matches||failed.size===sources.length;}
async function start(slot,index,reset){if(!allowed())return;const token=++generation,v=videos[slot];ready(v,index);if(reset)v.currentTime=0;try{await v.play();if(token!==generation)return;if(!allowed()){v.pause();return;}if(v.readyState<2)return;const old=videos[active];v.classList.add('is-current');if(old!==v){old.classList.remove('is-current');old.pause();}active=slot;idx=index;started=true;const next=(idx+1)%sources.length;if(!failed.has(next))ready(videos[1-active],next);label();}catch(e){if(token!==generation)return;if(e.name==='NotAllowedError'){manual=true;label();}else if(e.name!=='AbortError'){failed.add(index);if(failed.size<sources.length)start(1-slot,(index+1)%sources.length,true);else{pause();label();}}}}
function sync(){if(!allowed()){pause();label();return;}if(failed.size<sources.length)start(active,idx,!started);}
videos.forEach((v,slot)=>{v.addEventListener('ended',()=>{if(slot!==active)return;const next=(idx+1)%sources.length;start(failed.has(next)?active:1-active,failed.has(next)?idx:next,true);});v.addEventListener('loadedmetadata',()=>{v.defaultPlaybackRate=.5;v.playbackRate=.5;});});
btn.addEventListener('click',()=>{manual=!manual;label();sync();});
if('IntersectionObserver'in window)new IntersectionObserver(([e])=>{visible=e.isIntersecting;sync();},{threshold:.05}).observe(hero);
document.addEventListener('visibilitychange',sync);mq.addEventListener('change',sync);
// Preserve existing hamburger handler and all existing links. Add modal semantics and focus management.
const opener=document.getElementById('hamburger'),menu=document.getElementById('mobileMenu');
if(opener&&menu){const close=document.createElement('button');close.className='ks-futami-close';close.type='button';close.textContent='閉じる ×';menu.prepend(close);menu.setAttribute('role','dialog');menu.setAttribute('aria-label','サイトメニュー');opener.setAttribute('aria-controls',menu.id);let open=false,overflow='',previous=[];const focusable=()=>[...menu.querySelectorAll('a[href],button:not([disabled]),[tabindex]:not([tabindex="-1"])')].filter(e=>e.getClientRects().length);function update(){const state=menu.classList.contains('open');menu.setAttribute('aria-hidden',String(!state));menu.setAttribute('aria-modal',String(state));menu.inert=!state;opener.setAttribute('aria-expanded',String(state));if(state===open)return;open=state;body.classList.toggle('ks-futami-menu-open',open);if(open){overflow=document.documentElement.style.overflow;document.documentElement.style.overflow='hidden';previous=[...body.children].filter(e=>e!==menu&&!e.contains(menu)&&!['SCRIPT','STYLE','LINK'].includes(e.tagName)).map(e=>[e,e.inert]);previous.forEach(([e])=>e.inert=true);close.focus();}else{document.documentElement.style.overflow=overflow;previous.forEach(([e,value])=>e.inert=value);opener.focus();}sync();}close.addEventListener('click',()=>opener.click());new MutationObserver(update).observe(menu,{attributes:true,attributeFilter:['class']});document.addEventListener('keydown',e=>{if(!open)return;if(e.key==='Escape'){e.preventDefault();opener.click();}if(e.key==='Tab'){const f=focusable(),first=f[0],last=f[f.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus();}}});update();}
const scroll=()=>body.classList.toggle('ks-futami-scrolled',scrollY>18);addEventListener('scroll',scroll,{passive:true});scroll();body.classList.add('ks-futami-ready');label();sync();
})();

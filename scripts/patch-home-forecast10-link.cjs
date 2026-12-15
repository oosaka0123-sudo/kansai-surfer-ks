#!/usr/bin/env node
'use strict';
// Generate a reversible two-insertion patch for the live homepage. Never writes production.
const fs=require('node:fs'),assert=require('node:assert/strict');
const menuAnchor='<div class="mm-section">メインメニュー</div>';
const listAnchor='<!-- ============ ALL SPOTS ============ -->';
const menuLink='\n  <a data-ks-forecast10-link="menu" href="/forecast-10day/"><span class="mm-left"><i class="fa-solid fa-calendar-week" aria-hidden="true"></i>9地点・10日間の波予報</span></a>';
const card='<div data-ks-forecast10-link="home" style="max-width:1200px;margin:16px auto 28px;padding:0 18px"><a href="/forecast-10day/" style="display:flex;align-items:center;gap:14px;padding:20px 16px;border:1px solid var(--teal-pale);background:rgba(45,100,112,.16);color:var(--cream);text-decoration:none;min-height:72px"><i class="fa-solid fa-calendar-week" aria-hidden="true" style="color:var(--teal-pale);font-size:1.6rem"></i><span style="flex:1;min-width:0"><strong style="display:block;font-size:1.1rem">9地点・10日間の波予報</strong><small style="display:block;color:var(--cream-soft);margin-top:4px">次の休日、どこの海へ行く？ 波・風を一括比較</small></span><span aria-hidden="true">→</span></a></div>\n\n';
const count=(s,part)=>s.split(part).length-1;
function patch(home){
 assert.equal(count(home,menuAnchor),1,'menu marker changed');
 assert.equal(count(home,listAnchor),1,'all spots marker changed');
 assert.equal(count(home,'id="mobileMenu"'),1,'mobile menu changed');
 assert.equal(count(home,'id="bestSpotContainer"'),1,'best section changed');
 const mi=home.indexOf('id="mobileMenu"'),ma=home.indexOf(menuAnchor),ba=home.indexOf('id="bestSpotContainer"'),la=home.indexOf(listAnchor);
 assert(mi<ma&&ma<ba&&ba<la,'anchors out of order');
 if(home.includes('data-ks-forecast10-link=')){
  assert.equal(count(home,menuLink),1,'unexpected previous menu patch');
  assert.equal(count(home,card),1,'unexpected previous card patch');
  return home;
 }
 assert(!home.includes('href="/forecast-10day/"'),'unexpected existing link');
 const updated=home.replace(menuAnchor,menuAnchor+menuLink).replace(listAnchor,card+listAnchor);
 assert.equal(updated.replace(menuLink,'').replace(card,''),home,'unrelated bytes changed');
 return updated;
}
module.exports={patch,menuLink,card};
if(require.main===module){const [input,output]=process.argv.slice(2);assert(input&&output&&input!==output,'usage: input output');const original=fs.readFileSync(input);const s=original.toString('utf8');assert(Buffer.from(s).equals(original),'not UTF-8');fs.writeFileSync(output,patch(s),'utf8');console.log('HOME_TWO_INSERTIONS_OK')}

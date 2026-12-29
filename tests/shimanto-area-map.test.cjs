'use strict';
const {test}=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs');
const html=fs.readFileSync('shimanto/index.html','utf8');
const ids=['ukibuchi','irino','futami','hirano','oki'];
test('five known point pages, native links and map labels',()=>{
 for(const id of ids){
  assert.equal([...html.matchAll(new RegExp('href="/'+id+'\\.html" data-spot="'+id+'"','g'))].length,2,id);
 }
 assert.equal((html.match(/class="pin"/g)||[]).length,5);
 assert.equal((html.match(/class="spot-link"/g)||[]).length,5);
 assert.match(html,/id="selected-link" href="\/ukibuchi\.html"/);
});
test('map attribution and location uncertainty are explicit',()=>{
 assert.match(html,/https:\/\/www\.gsi\.go\.jp\/kankyochiri\/gm_jpn\.html/);
 assert.match(html,/class="land" d="M[^"]+Z"/);
 assert.match(html,/未検証/);
 assert.match(html,/入水地点を示すものではありません/);
});
test('only existing local blog index, no new forecast API or external scripts',()=>{
 assert.doesNotMatch(html,/<script[^>]+src=|XMLHttpRequest|api\.open-meteo|google\.maps/i);
 assert.equal((html.match(/fetch\s*\(/g)||[]).length,2);
 assert.match(html,/fetch\("\/local-blog\/posts\.json"/);
 assert.match(html,/fetch\("\/shimanto\/forecast-cache\.json"/);
 assert.match(html,/data-cache-ready="false" data-source-approval=""/);
 assert.match(html,/link rel="canonical" href="https:\/\/kansai\.rss7\.net\/shimanto\/"/);
 assert.match(html,/aria-live="polite"/);
 assert.match(html,/<noscript>/);
});

test('common shell and SEO sections remain scoped to the new area',()=>{
 assert.match(html,/class="top-bar"/);
 assert.match(html,/aria-expanded="false" aria-controls="mobileMenu"/);
 assert.match(html,/href="\/nami_common\.css\?v=1018"/);
 assert.match(html,/class="footer-sns"/);
 assert.equal((html.match(/class="ks-guide-row"/g)||[]).length,9);
 assert.match(html,/id="compare-title"/);
 assert.match(html,/id="features-title"/);
 assert.match(html,/id="area-stories"/);
 assert.equal((html.match(/class="area-story"/g)||[]).length,4);
 assert.equal((html.match(/<svg viewBox="0 0 360 410"/g)||[]).length,1);
});

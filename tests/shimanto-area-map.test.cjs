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
test('no new API, runtime data or external scripts',()=>{
 assert.doesNotMatch(html,/<script[^>]+src=|fetch\s*\(|XMLHttpRequest|api\.open-meteo|google\.maps/i);
 assert.match(html,/link rel="canonical" href="https:\/\/kansai\.rss7\.net\/shimanto\/"/);
 assert.match(html,/aria-live="polite"/);
 assert.match(html,/<noscript>/);
});

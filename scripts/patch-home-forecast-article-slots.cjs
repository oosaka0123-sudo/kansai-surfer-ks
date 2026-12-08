'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const before="+ '<h3>' + fallbackTitle + '</h3><p>' + fallbackDesc + '</p>'", after="+ '<h3>\u30e1\u30f3\u30c6\u30ca\u30f3\u30b9\u4e2d</h3><p>\u6ce2\u60c5\u5831\u8a18\u4e8b\u306e\u66f4\u65b0\u3092\u8abf\u6574\u4e2d\u3067\u3059\u3002\u5404\u30dd\u30a4\u30f3\u30c8\u306e\u6ce2\u60c5\u5831\u306f\u30da\u30fc\u30b8\u4e0a\u90e8\u304b\u3089\u3054\u78ba\u8a8d\u304f\u3060\u3055\u3044\u3002</p>'";
function patch(html){
  const anchor='function buildForecastCard(article, metaLabel, fallbackTitle, fallbackDesc) {';
  assert.equal(html.split(anchor).length,2);
  const start=html.indexOf(anchor), end=html.indexOf('  const img = getArticleImage(article);',start);
  assert.ok(end>start);
  const branch=html.slice(start,end);
  assert.ok(branch.includes('if (!article) {'));
  assert.equal(branch.split(before).length,2);
  assert.equal(html.split(before).length,2);
  assert.ok(html.includes('const tomorrowArticle = selectIssue'));
  const out=html.replace(before,after);
  assert.equal(out.replace(after,before),html);
  const blocks=[...out.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].filter(m=>m[1].includes('async function loadArticles()'));
  assert.equal(blocks.length,1);
  new vm.Script(blocks[0][1]);
  const fn=out.slice(start,out.indexOf('function buildBlogCard(',start));
  const render=vm.runInNewContext(fn+'\nbuildForecastCard',{getArticleImage:()=>'',getArticleUrl:()=>'/test',escapeHtml:s=>s});
  assert.ok(render(null,'today','old','old').includes(after.slice(3,-1)));
  assert.ok(render(null,'tomorrow','old','old').includes(after.slice(3,-1)));
  assert.ok(render({title:'LIVE',excerpt:'BODY'},'today','old','old').includes('<h3>LIVE</h3><p>BODY</p>'));
  assert.ok(!render({title:'LIVE',excerpt:'BODY'},'today','old','old').includes(after.slice(3,-1)));
  return out;
}
if(process.argv.length===4){
  const original=fs.readFileSync(process.argv[2]);
  const html=original.toString('utf8');
  assert.ok(Buffer.from(html).equals(original),'UTF-8 roundtrip');
  fs.writeFileSync(process.argv[3],patch(html));
  console.log('PASS: both empty cards show maintenance; published articles unchanged; exact one-line patch');
}else if(process.argv.length!==2){throw Error('usage: [before after]');}

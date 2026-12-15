'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const before="+ '<h3>メンテナンス中</h3><p>波情報記事の更新を調整中です。各ポイントの波情報はページ上部からご確認ください。</p>'", after="+ (metaLabel === '明日の予想' ? '<h3>' + escapeHtml(fallbackTitle) + '</h3><p>' + escapeHtml(fallbackDesc || '時間をおいて再度ご確認ください。') + '</p>' : '<h3>メンテナンス中</h3><p>波情報記事の更新を調整中です。各ポイントの波情報はページ上部からご確認ください。</p>')";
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
  assert.ok(render(null,'今日の波情報','old','old').includes('メンテナンス中'));
  assert.ok(render(null,'明日の予想','明日の記事はまだありません','公開されたら表示').includes('<h3>明日の記事はまだありません</h3><p>公開されたら表示</p>'));
  assert.ok(render(null,'明日の予想','読み込み失敗','').includes('<h3>読み込み失敗</h3><p>時間をおいて再度ご確認ください。</p>'));
  assert.ok(render({title:'LIVE',excerpt:'BODY'},'today','old','old').includes('<h3>LIVE</h3><p>BODY</p>'));
  assert.ok(!render({title:'LIVE',excerpt:'BODY'},'today','old','old').includes(after.slice(3,-1)));
  return out;
}
if(process.argv.length===4){
  const original=fs.readFileSync(process.argv[2]);
  const html=original.toString('utf8');
  assert.ok(Buffer.from(html).equals(original),'UTF-8 roundtrip');
  fs.writeFileSync(process.argv[3],patch(html));
  console.log('PASS: tomorrow pending and error differentiated; today and published articles unchanged; exact one-line patch');
}else if(process.argv.length!==2){throw Error('usage: [before after]');}

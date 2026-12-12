'use strict';
// Apply only to a fresh, verified production homepage copy. Never writes to production.
const fs = require('node:fs');
const assert = require('node:assert/strict');
// Restore the original profile embed. Do not pin an individual post.
const marker = '<!-- ============ LATEST ARTICLES ============ -->';
const id = 'ks-home-instagram';
const block = `<!-- ============ LATEST INSTAGRAM ============ -->
<section class="main-forecast-section" id="ks-home-instagram" aria-labelledby="ks-home-instagram-heading">
  <h2 class="section-title" id="ks-home-instagram-heading">
    <i class="fa-brands fa-instagram ico" aria-hidden="true"></i>
    関西サーファー Instagram
  </h2>
  <div style="width:100%;max-width:540px;margin:0 auto;">
    <iframe src="https://www.instagram.com/kansaisurfer.ks/embed/" title="関西サーファー公式Instagramの最新投稿"
      width="540" height="440" loading="lazy" style="display:block;width:100%;height:clamp(400px,calc(75vw + 150px),600px);border:0;border-radius:6px;background:#fff;"></iframe>
    <div class="meta" style="margin-top:10px;text-align:center;">
      <a href="https://www.instagram.com/kansaisurfer.ks/" target="_blank" rel="noopener noreferrer" style="color:var(--coral);">@kansaisurfer.ks · Instagramで見る →</a>
    </div>
  </div>
</section>

`;
function patch(source) {
  assert.equal(source.split(marker).length, 2, 'Unexpected article marker count');
  const index = source.indexOf(marker);
  const before = source.slice(0,index);
  assert.match(before, /youtube-card[\s\S]*?<\/section>\s*$/, 'YouTube section not found before article marker');
  assert.equal((before.match(/class="[^"]*youtube-card featured|class="[^"]*featured youtube-card/g)||[]).length,1,'Unexpected YouTube card count');
  if (source.includes(id)) {
    const current = block.replace("src=\"https://www.instagram.com/kansaisurfer.ks/embed/\" title=\"関西サーファー公式Instagramの最新投稿\"\n      width=\"540\" height=\"440\" loading=\"lazy\" style=\"display:block;width:100%;height:clamp(400px,calc(75vw + 150px),600px);", "src=\"https://www.instagram.com/p/Dgqm3JmHwat/embed/\" title=\"関西サーファー公式Instagramの投稿\"\n      width=\"540\" height=\"660\" loading=\"lazy\" style=\"display:block;width:100%;height:clamp(580px,calc(112.5vw + 220px),900px);");
    const existing = source.includes('\r\n') ? current.replace(/\n/g,'\r\n') : current;
    const revised = source.includes('\r\n') ? block.replace(/\n/g,'\r\n') : block;
    assert.ok(source.slice(0,index).endsWith(existing), 'Existing Instagram section differs from the reviewed baseline');
    assert.equal(source.split(existing).length,2,'Unexpected existing section count');
    return source.replace(existing,revised);
  }
  const insert = source.includes('\r\n') ? block.replace(/\n/g,'\r\n') : block;
  const result = source.slice(0,index) + insert + source.slice(index);
  assert.equal(result.replace(insert,''),source,'Unrelated bytes changed');
  return result;
}
if (require.main === module) {
  const [input,output] = process.argv.slice(2);
  assert.ok(input && output && require('node:path').resolve(input)!==require('node:path').resolve(output),'Use separate input and output files');
  const bytes = fs.readFileSync(input);
  const source = bytes.toString('utf8');
  assert.ok(Buffer.from(source,'utf8').equals(bytes),'Invalid UTF-8');
  fs.writeFileSync(output,patch(source),{flag:'wx'});
  console.log('OK: Instagram section updated between YouTube and articles; all other bytes unchanged.');
}
module.exports = {patch};

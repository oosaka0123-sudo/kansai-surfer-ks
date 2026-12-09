// Contract: the daily Haiku 5.5 article (auto_wave_today.php, slug YYYY-MM-DD-wave-today[-YYYYMMDD])
// lands in the homepage "今日の波情報" card on its own day, using the live selector from
// PR #242 (released to the production homepage on 2026-12-07; copied verbatim below because
// main's patch script was later replaced by the #249 maintenance-notice patch).
const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('vm');
const selector=String.raw`    // Never show an old issue as today's forecast or a morning issue as tomorrow's.
    const dayAt = (offset) => new Date(Date.now() + (9 + 24 * offset) * 3600000).toISOString().slice(0, 10);
    const selectIssue = (kind, target) => {
      return published.find(a => {
        const slug = String(a.slug || '');
        const title = String(a.title || '').trim();
        const liveDate = String(a.date || '').replace(/\./g, '-');
        const dated = slug.match(/^(\d{4}-\d{2}-\d{2})-wave-(today|forecast)(?:-(\d{4})(\d{2})(\d{2}))?$/);
        if (!dated || liveDate !== dated[1]) return false;
        const targetDate = dated[3] ? [dated[3], dated[4], dated[5]].join('-') : dated[1];
        if (targetDate !== target) return false;
        // One published morning issue used a forecast slug. Do not infer an issue's
        // slot from its headline: a legitimate evening issue can say "朝の波情報".
        const legacyMorning = slug === '2026-12-05-wave-forecast-20261206' &&
          title === '12月6日（日）朝の波情報｜関西サーファーKS';
        if (kind === 'today') return (dated[2] === 'today' && dated[1] === target) || legacyMorning;
        return dated[2] === 'forecast' && dated[1] === dayAt(0) && !legacyMorning;
      }) || null;
    };
    const todayArticle = selectIssue('today', dayAt(0));
    const tomorrowArticle = selectIssue('tomorrow', dayAt(1));`;
function slots(published,nowIso){
  class Fixed extends Date{static now(){return Date.parse(nowIso);}}
  return vm.runInNewContext(selector+'\n[todayArticle, tomorrowArticle]',{Date:Fixed,published});
}
const today={slug:'2026-12-10-wave-today-20261210',title:'12月10日の波情報',date:'2026.12.10'};
const yesterday={slug:'2026-12-09-wave-today-20261209',title:'12月9日の波情報',date:'2026.12.09'};
test('today auto article fills the today card the same morning (JST)',()=>{
  const [t,m]=slots([today,yesterday],'2026-12-09T22:40:00Z'); // 07:40 JST on 12/10
  assert.equal(t,today);assert.equal(m,null);
});
test('yesterday article is never shown as today',()=>{
  const [t]=slots([yesterday],'2026-12-09T22:40:00Z');
  assert.equal(t,null);
});
test('plain wave-today slug also works',()=>{
  const plain={...today,slug:'2026-12-10-wave-today'};
  assert.equal(slots([plain],'2026-12-10T03:00:00Z')[0],plain);
});

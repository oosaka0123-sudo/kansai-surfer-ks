<?php
declare(strict_types=1);
function ks_e(string $s): string {return htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');}
function ks_str(mixed $v): string {return is_string($v) ? $v : '';}
function ks_rows(mixed $v): array {return is_array($v) ? array_values(array_filter($v, 'is_array')) : [];}
function ks_slug(string $s): bool {return preg_match('/\A[a-z0-9][a-z0-9-]{0,63}\z/D', $s) === 1;}
function ks_media(mixed $v, string $kind='image'): string {
    $s=ks_str($v);
    $ext=$kind==='video'?'(?:mp4|webm)':'(?:avif|webp|jpg|jpeg|png)';
    return preg_match('~\A/rider/media/(?:[a-z0-9_-]+/)*[a-z0-9_-]+\.' . $ext . '\z~iD', $s)===1 ? $s : '';
}
function ks_social(mixed $v, string $host): string {
    $s=ks_str($v); $p=parse_url($s);
    if(!is_array($p)||($p['scheme']??'')!=='https'||(isset($p['user'])||isset($p['pass']))||isset($p['port'])||!in_array(strtolower($p['host']??''),[$host,'www.'.$host],true)||!isset($p['path'])||$p['path']==='/')return '';
    return filter_var($s,FILTER_VALIDATE_URL)?$s:'';
}
function ks_riders(): array {
    $raw=@file_get_contents(__DIR__.'/riders.json');
    if($raw===false) return [];
    $data=json_decode($raw,true);
    return array_values(array_filter(ks_rows($data['riders']??[]),static function(array $r):bool {
        return ($r['published']??false)===true && ks_slug(ks_str($r['id']??'')) && trim(ks_str($r['name']??''))!=='';
    }));
}
function ks_find(array $rows, string $id): ?array {if(!ks_slug($id))return null;foreach($rows as $r)if(($r['id']??null)===$id)return $r;return null;}
function ks_profile_url(string $id): string {return '/rider/profile.php?id='.rawurlencode($id);}
function ks_head(string $title, string $description, string $canonical, bool $index=true): void {
    ?><!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title><?=ks_e($title)?></title><meta name="description" content="<?=ks_e($description)?>"><meta name="robots" content="<?=$index?'index,follow':'noindex,follow'?>"><link rel="canonical" href="<?=ks_e('https://kansai.rss7.net'.$canonical)?>"><meta property="og:type" content="website"><meta property="og:title" content="<?=ks_e($title)?>"><meta property="og:description" content="<?=ks_e($description)?>"><meta property="og:url" content="<?=ks_e('https://kansai.rss7.net'.$canonical)?>"><meta name="theme-color" content="#0b1d2a"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@400;600;800&family=Fraunces:ital,opsz,wght@0,9..144,300;0,9..144,500;1,9..144,300&family=Noto+Sans+JP:wght@300;400;500;700;900&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet"><link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css"><link rel="icon" href="/favicon.ico" type="image/x-icon"><link rel="stylesheet" href="/nami_common.css?v=1018"><link rel="stylesheet" href="/rider/style.css?v=20261209-shell"></head><body><a class="skip" href="#main">本文へ</a>
<header class="top-bar">
  <a href="/index.html" class="logo" style="text-decoration:none;">
    <img src="/img/logo-ks-white.png" alt="KS" style="height:36px;width:auto;margin-right:8px;vertical-align:middle;">
    <span class="en">Kansai Surf</span>
  </a>
  <nav class="nav-pc">
    <a href="/isonoura.html"><i class="fa-solid fa-water"></i>磯ノ浦</a>
    <a href="/kounohama.html"><i class="fa-solid fa-water"></i>国府の浜</a>
    <a href="/ikumi.html"><i class="fa-solid fa-water"></i>生見</a>
    <a href="/komatsu.html"><i class="fa-solid fa-water"></i>小松海岸</a>
    <a href="/irago.html"><i class="fa-solid fa-water"></i>伊良湖</a>
    <a href="/shizunami.html"><i class="fa-solid fa-water"></i>静波</a>
    <a href="/hamadutu.html"><i class="fa-solid fa-water"></i>浜詰</a>
    <a href="/takahama.html"><i class="fa-solid fa-water"></i>高浜</a>
    <a href="/hakuto.html"><i class="fa-solid fa-water"></i>白兎</a>
    <a href="/rider/" data-ks-rider-link="desktop">KSライダー募集</a>
  </nav>
  <div class="sns-buttons">
    <a href="https://www.instagram.com/kansaisurfer.ks/" target="_blank" rel="noopener" aria-label="Instagram">
      <i class="fa-brands fa-instagram"></i>
    </a>
    <a href="https://facebook.com/kansaisurfer" target="_blank" rel="noopener" aria-label="Facebook">
      <i class="fa-brands fa-facebook"></i>
    </a>
  </div>
  <button class="hamburger" id="hamburger" type="button" aria-expanded="false" aria-controls="mobileMenu" aria-label="メニュー">
    <span></span><span></span><span></span>
  </button>
  <span class="tag-live" id="clockTag"><span class="dot"></span>LIVE --:--</span>
</header>
<div class="mobile-menu" id="mobileMenu">
  <div class="mm-section">メインメニュー</div>
  <a href="/index.html"><span class="mm-left"><i class="fa-solid fa-house"></i>ホーム</span></a>
  <a href="/blog/index.php"><span class="mm-left"><i class="fa-solid fa-newspaper"></i>ブログ</span></a>
  <a href="https://suzuri.jp/kansaisurfer" target="_blank" rel="noopener"><span class="mm-left"><i class="fa-solid fa-shirt"></i>ショップ</span></a>

  <a href="/rider/" data-ks-rider-link="menu"><span class="mm-left"><i class="fa-solid fa-users" aria-hidden="true"></i>KSライダー募集</span></a>
  <div class="mm-section">サーフポイント</div>
  <a href="/isonoura.html"><span class="mm-left"><i class="fa-solid fa-water"></i>磯ノ浦（和歌山）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/isonoura_guide.html';">GUIDE</span></a>
  <a href="/kounohama.html"><span class="mm-left"><i class="fa-solid fa-water"></i>伊勢・国府の浜（三重）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/kounohama_guide.html';">GUIDE</span></a>
  <a href="/ikumi.html"><span class="mm-left"><i class="fa-solid fa-water"></i>四国・生見（高知）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/ikumi_guide.html';">GUIDE</span></a>
  <a href="/komatsu.html"><span class="mm-left"><i class="fa-solid fa-water"></i>四国・小松海岸（徳島）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/komatsu_guide.html';">GUIDE</span></a>
  <a href="/irago.html"><span class="mm-left"><i class="fa-solid fa-water"></i>伊良湖（愛知）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/irago_guide.html';">GUIDE</span></a>
  <a href="/shizunami.html"><span class="mm-left"><i class="fa-solid fa-water"></i>静波（静岡）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/shizunami_guide.html';">GUIDE</span></a>
  <a href="/hamadutu.html"><span class="mm-left"><i class="fa-solid fa-water"></i>浜詰（京都・日本海）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/hamadutu_guide.html';">GUIDE</span></a>
  <a href="/takahama.html"><span class="mm-left"><i class="fa-solid fa-water"></i>高浜（福井・日本海）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/takahama_guide.html';">GUIDE</span></a>
  <a href="/hakuto.html"><span class="mm-left"><i class="fa-solid fa-water"></i>白兎（鳥取・日本海）</span><span class="mm-guide-badge" onclick="event.preventDefault();event.stopPropagation();location.href='/hakuto_guide.html';">GUIDE</span></a>

  <div data-ks-shimanto="menu" style="display:contents"><div class="mm-section" style="font-size:12px">高知・四万十エリア</div>
  <a href="/ukibuchi.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>大方浮鞭</span></a>
  <a href="/irino.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>入野</span></a>
  <a href="/futami.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>双海</span></a>
  <a href="/hirano.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>平野</span></a>
  <a href="/oki.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>大岐の浜</span></a></div>
  <div class="mm-section" data-ks-shimane-menu="1" style="font-size:12px">島根エリア</div>
<a href="/shimane-koura.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>古浦</span></a>
<a href="/shimane-kumura.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>久村</span></a>
<a href="/shimane-hane.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>波根</span></a>
<a href="/shimane-senjo.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>千畳</span></a>
<a href="/shimane-otsuka.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>大塚</span></a>
<div class="mm-section">その他</div>
  <a href="/about.html"><span class="mm-left"><i class="fa-solid fa-circle-info"></i>当サイトについて</span></a>
  <a href="/contact.html"><span class="mm-left"><i class="fa-solid fa-envelope"></i>お問い合わせ</span></a>

</div>
<?php
}
function ks_footer():void{?>
<footer>
  <a href="https://kansai.rss7.net/index.html" class="logo" style="text-decoration:none;justify-content:center;">
    <img src="https://kansai.rss7.net/img/logo-ks-white.png" alt="KS" style="height:24px;width:auto;margin-right:6px;vertical-align:middle;">
    <span class="en" style="font-size:0.75rem;">Kansai Surf</span>
  </a>

  <div class="footer-sns" style="display:flex;align-items:center;justify-content:center;gap:24px;margin:22px 0;padding:8px 0;">
    <a href="https://www.instagram.com/kansaisurfer.ks/" target="_blank" rel="noopener" aria-label="Instagram" title="Instagram" style="color:var(--cream-soft);font-size:1.7rem;line-height:1;padding:6px;text-decoration:none;"><i class="fa-brands fa-instagram" aria-hidden="true"></i></a>
    <a href="https://facebook.com/kansaisurfer" target="_blank" rel="noopener" aria-label="Facebook" title="Facebook" style="color:var(--cream-soft);font-size:1.7rem;line-height:1;padding:6px;text-decoration:none;"><i class="fa-brands fa-facebook" aria-hidden="true"></i></a>
    <a href="https://www.tiktok.com/@ks295223" target="_blank" rel="noopener" aria-label="TikTok" title="TikTok" style="color:var(--cream-soft);font-size:1.7rem;line-height:1;padding:6px;text-decoration:none;"><i class="fa-brands fa-tiktok" aria-hidden="true"></i></a>
    <a href="https://x.com/kansaisurfer" target="_blank" rel="noopener" aria-label="X" title="X" style="color:var(--cream-soft);font-size:1.7rem;line-height:1;padding:6px;text-decoration:none;"><i class="fa-brands fa-x-twitter" aria-hidden="true"></i></a>
    <a href="https://www.youtube.com/@kansaisurfes" target="_blank" rel="noopener" aria-label="YouTube" title="YouTube" style="color:var(--cream-soft);font-size:1.7rem;line-height:1;padding:6px;text-decoration:none;"><i class="fa-brands fa-youtube" aria-hidden="true"></i></a>
  </div>

  <div class="footer-links">
    <a href="https://kansai.rss7.net/index.html"><i class="fa-solid fa-house" aria-hidden="true"></i> ホーム</a>
    <a href="https://kansai.rss7.net/blog/index.php"><i class="fa-solid fa-newspaper" aria-hidden="true"></i> ブログ</a>
    <a href="https://suzuri.jp/kansaisurfer" target="_blank" rel="noopener"><i class="fa-solid fa-shirt" aria-hidden="true"></i> ショップ</a>
    <a href="/rider/" data-ks-rider-link="footer"><i class="fa-solid fa-users" aria-hidden="true"></i> KSライダー募集</a>
  </div>

  <div class="footer-links">
    <a href="https://kansai.rss7.net/isonoura.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 磯ノ浦</a>
    <a href="https://kansai.rss7.net/kounohama.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 伊勢</a>
    <a href="https://kansai.rss7.net/ikumi.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 生見</a>
    <a href="https://kansai.rss7.net/komatsu.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 小松</a>
    <a href="https://kansai.rss7.net/irago.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 伊良湖</a>
    <a href="https://kansai.rss7.net/shizunami.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 静波</a>
    <a href="https://kansai.rss7.net/hamadutu.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 浜詰</a>
    <a href="https://kansai.rss7.net/takahama.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 高浜</a>
    <a href="https://kansai.rss7.net/hakuto.html"><i class="fa-solid fa-water" aria-hidden="true"></i> 白兎</a>
  </div>

  <nav data-ks-shimane-footer="1" aria-label="島根エリアの波情報" style="display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:2px 10px;margin:4px auto 14px;padding:0 10px;font-size:0.75rem;line-height:1.5;color:var(--cream-soft);">
    <span style="color:var(--teal-pale);font-size:0.68rem;letter-spacing:0.06em;white-space:nowrap;">島根エリア</span><a href="https://kansai.rss7.net/shimane-koura.html" style="font-size:inherit;color:inherit;line-height:1.5;padding:5px 4px;white-space:nowrap;">古浦</a><a href="https://kansai.rss7.net/shimane-kumura.html" style="font-size:inherit;color:inherit;line-height:1.5;padding:5px 4px;white-space:nowrap;">久村</a><a href="https://kansai.rss7.net/shimane-hane.html" style="font-size:inherit;color:inherit;line-height:1.5;padding:5px 4px;white-space:nowrap;">波根</a><a href="https://kansai.rss7.net/shimane-senjo.html" style="font-size:inherit;color:inherit;line-height:1.5;padding:5px 4px;white-space:nowrap;">千畳</a><a href="https://kansai.rss7.net/shimane-otsuka.html" style="font-size:inherit;color:inherit;line-height:1.5;padding:5px 4px;white-space:nowrap;">大塚</a>
  </nav>

  <div class="footer-links" style="margin-bottom:16px;">
    <span style="color:var(--teal-pale);font-family:'JetBrains Mono',monospace;font-size:0.65rem;letter-spacing:0.1em;align-self:center;"><i class="fa-solid fa-book-open" aria-hidden="true"></i> GUIDE</span>
    <a href="https://kansai.rss7.net/isonoura_guide.html">磯ノ浦ガイド</a>
    <a href="https://kansai.rss7.net/kounohama_guide.html">国府の浜ガイド</a>
    <a href="https://kansai.rss7.net/ikumi_guide.html">生見ガイド</a>
    <a href="https://kansai.rss7.net/komatsu_guide.html">小松ガイド</a>
    <a href="https://kansai.rss7.net/irago_guide.html">伊良湖ガイド</a>
    <a href="https://kansai.rss7.net/shizunami_guide.html">静波ガイド</a>
    <a href="https://kansai.rss7.net/hamadutu_guide.html">浜詰ガイド</a>
    <a href="https://kansai.rss7.net/takahama_guide.html">高浜ガイド</a>
    <a href="https://kansai.rss7.net/hakuto_guide.html">白兎ガイド</a>
  </div>

  <div class="footer-links">
    <a href="https://kansai.rss7.net/contact.html"><i class="fa-solid fa-envelope" aria-hidden="true"></i> お問い合わせ</a>
    <a href="https://kansai.rss7.net/about.html"><i class="fa-solid fa-circle-info" aria-hidden="true"></i> 当サイトについて</a>
    <a href="https://kansai.rss7.net/privacy.html"><i class="fa-solid fa-shield-halved" aria-hidden="true"></i> プライバシーポリシー</a>
  </div>

  <div class="attr"><i class="fa-solid fa-cloud" aria-hidden="true"></i> Weather data by <a href="https://open-meteo.com" target="_blank" rel="noopener">Open-Meteo.com</a></div>
  <div class="attr" style="margin-top:14px;">
    <a href="https://kiseki.rss7.net/" target="_blank" rel="noopener">映像工房 軌跡</a> ·
    <a href="https://bitframe.rss7.net/" target="_blank" rel="noopener">AI動画CM制作.bitframe</a> ·
    <a href="https://rss7.net/" target="_blank" rel="noopener">RSS7 AI Works 総合制作</a> ·
    <a href="https://sleague.rss7.net/" target="_blank" rel="noopener"><i class="fa-solid fa-trophy" aria-hidden="true"></i> S.LEAGUE NOW</a> ·
    <a href="https://surfboard.rss7.net/" target="_blank" rel="noopener"><i class="fa-solid fa-person-surfing" aria-hidden="true"></i> Surfboard Finder｜45〜60歳のための次の1本診断</a>
  </div>
  <div class="attr" data-ks-regional-sites="1" style="margin:8px 0 4px;font-size:0.68rem;letter-spacing:0.02em;line-height:1.5;">
    <a href="https://kanto.rss7.net/" style="color:inherit;font-size:inherit;padding:4px 6px;">関東サーファーKS</a> ·
    <a href="https://kyushu.rss7.net/" style="color:inherit;font-size:inherit;padding:4px 6px;">九州サーファーKS</a>
  </div>
  <div class="attr">© 2026 関西サーファー.ks · MADE IN OSAKA</div>
</footer>
<script>(()=>{const b=document.getElementById("hamburger"),m=document.getElementById("mobileMenu"),clock=document.getElementById("clockTag");function set(open){b.classList.toggle("active",open);m.classList.toggle("open",open);b.setAttribute("aria-expanded",String(open));}b.addEventListener("click",()=>set(!m.classList.contains("open")));m.addEventListener("click",e=>{if(e.target.closest("a"))set(false);});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&m.classList.contains("open")){set(false);b.focus();}});const fmt=new Intl.DateTimeFormat("ja-JP",{timeZone:"Asia/Tokyo",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});function tick(){clock.replaceChildren(Object.assign(document.createElement("span"),{className:"dot"}),document.createTextNode("LIVE "+fmt.format(new Date())+" JST"));}tick();setInterval(tick,15000);})();</script>
</body></html><?php }

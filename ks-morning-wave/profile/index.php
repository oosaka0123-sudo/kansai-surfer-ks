<?php
declare(strict_types=1);
// Public, read-only author page. No query parameters, writes, or network requests.
function e(string $s): string { return htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
function kiyama_articles(string $file): array {
    if (!is_file($file) || !is_readable($file)) return [];
    $size = @filesize($file);
    if ($size === false || $size > 24 * 1024 * 1024) return [];
    $raw = @file_get_contents($file);
    $items = is_string($raw) ? json_decode($raw, true) : null;
    if (!is_array($items)) return [];
    $out = [];
    foreach ($items as $item) {
        if (!is_array($item) || ($item['status'] ?? '') !== 'published') continue;
        $slug = $item['slug'] ?? '';
        $title = $item['title'] ?? '';
        if (!is_string($slug) || !is_string($title) || trim($title) === '') continue;
        if (!preg_match('/^(\d{4})-(\d{2})-(\d{2})-wave-today-\1\2\3$/D', $slug)) continue;
        $body = $item['htmlBody'] ?? $item['body'] ?? '';
        // Require a byline marker, not just a morning slug (maintenance posts share that pattern).
        if (!is_string($body) || !preg_match('/木山(?:です|でした)/u', strip_tags($body))) continue;
        $thumb = $item['thumb'] ?? '';
        if (!is_string($thumb) || !preg_match('~^img/[a-zA-Z0-9._-]+\.(?:webp|png|jpe?g)$~D', $thumb)) $thumb = '';
        $out[$slug] = ['slug'=>$slug,'title'=>$title,'date'=>substr($slug,0,10),'thumb'=>$thumb];
    }
    krsort($out, SORT_STRING);
    return array_slice(array_values($out), 0, 12);
}
$articles = kiyama_articles(dirname(__DIR__) . '/blog/articles.json');
$live = count($articles) > 0;
if (!$live) {
    // Individually verified public article URLs at the time of the page's preparation.
    $articles = [
        ['slug'=>'2027-01-02-wave-today-20270102','title'=>'1月2日 今日の波情報｜関西波ランキング BEST9','date'=>'2027-01-02','thumb'=>'img/2027-01-02-wave-today-20270102.webp'],
        ['slug'=>'2027-01-01-wave-today-20270101','title'=>'1月1日 今日の波情報｜関西波ランキング BEST9','date'=>'2027-01-01','thumb'=>'img/2027-01-01-wave-today-20270101.webp'],
    ];
}
?>
<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>木山 誠｜関西サーファーKS 公式ライター</title>
<meta name="description" content="関西サーファーKSの朝刊ライター・波予報担当、木山誠のプロフィールと最新の波情報記事。">
<link rel="canonical" href="https://kansai.rss7.net/kiyama/">
<meta property="og:type" content="profile">
<meta property="og:title" content="木山 誠｜関西サーファーKS">
<meta property="og:description" content="朝刊ライター・波予報担当 木山誠のプロフィールと記事一覧。">
<meta property="og:url" content="https://kansai.rss7.net/kiyama/">
<meta property="og:image" content="https://kansai.rss7.net/blog/img/writer-kiyama-avatar.webp">
<meta name="theme-color" content="#0b1d2a">

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@400;600;800&family=Fraunces:ital,opsz,wght@0,9..144,300;0,9..144,500;1,9..144,300&family=Noto+Sans+JP:wght@300;400;500;700;900&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<link rel="icon" href="/favicon.ico" type="image/x-icon">
<link rel="stylesheet" href="/nami_common.css?v=1018">
<style>
.sns-buttons {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-right: 8px;
}
.sns-buttons a {
  color: #fff;
  font-size: 22px;
  opacity: 0.85;
  transition: opacity 0.2s;
  text-decoration: none;
}
.sns-buttons a:hover {
  opacity: 1;
  color: #ff6b35;
}

footer #ks-sister-sites {margin:4px auto;color:#94a3b8;text-align:center;font-size:.75rem;line-height:1.5;}
footer #ks-sister-sites summary {display:list-item;list-style-position:inside;width:fit-content;max-width:100%;margin:auto;padding:13px 8px;cursor:pointer;}
footer #ks-sister-sites ul {list-style:none;display:flex;flex-wrap:wrap;justify-content:center;gap:0 10px;margin:0;padding:0;}
footer #ks-sister-sites li {margin:0;padding:0;max-width:100%;}
footer #ks-sister-sites a {display:block;padding:12px 6px;color:inherit;font-size:inherit;text-decoration:underline;text-underline-offset:2px;}
footer #ks-sister-sites a:hover,footer #ks-sister-sites a:focus-visible {color:#fff;}
footer #ks-sister-sites summary:focus-visible,footer #ks-sister-sites a:focus-visible {outline:2px solid currentColor;outline-offset:2px;}

/* The shell above matches the live Kansai homepage. Profile styles are isolated below. */
body.ks-kiyama-page {padding-bottom:0}
.kp-main{background:var(--ink);color:var(--cream);line-height:1.75}
.kp-main a{color:inherit;text-decoration:none}
.kp-main a:focus-visible{outline:2px solid var(--coral-soft);outline-offset:4px}
.kp-wrap{max-width:1160px;margin:0 auto;padding:0 24px}
.kp-hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-items:center;gap:clamp(28px,5vw,70px);padding:44px 0 38px}
.kp-eyebrow{font-size:.76rem;font-weight:700;letter-spacing:.12em;color:var(--coral-soft);display:flex;align-items:center;gap:10px}
.kp-eyebrow:before{content:"";width:23px;height:2px;background:var(--coral)}
.kp-name{font-family:"Shippori Mincho B1",serif;font-size:clamp(3rem,6vw,5rem);font-weight:800;line-height:1.15;letter-spacing:.07em;margin:16px 0 3px;color:var(--cream)}
.kp-roman{font-family:"Fraunces",serif;font-size:clamp(.95rem,2.1vw,1.3rem);letter-spacing:.14em;color:var(--teal-pale)}
.kp-role{font-size:.95rem;font-weight:700;margin:18px 0 6px;color:var(--cream)}
.kp-intro{max-width:32rem;font-size:.94rem;color:var(--cream-soft);margin:10px 0 21px}
.kp-actions{display:flex;flex-wrap:wrap;gap:9px}
.kp-main .kp-btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;padding:11px 16px;min-height:45px;border:1px solid var(--line);border-radius:4px;font-size:.83rem;font-weight:700;transition:background .18s,border-color .18s}
.kp-main .kp-primary{background:var(--teal);border-color:var(--teal-pale);color:#fff}
.kp-main .kp-primary:hover,.kp-main .kp-secondary:hover{background:#254856;border-color:var(--teal-pale)}
.kp-main .kp-secondary{background:rgba(255,255,255,.035);color:var(--cream)}
.kp-portrait{position:relative;overflow:hidden;aspect-ratio:1.07;background:#142e3e;border:1px solid var(--line);border-radius:7px}
.kp-portrait img{position:absolute;width:275%;max-width:none;height:auto;right:0;top:-30%;display:block}
.kp-portrait-note{position:absolute;bottom:13px;right:13px;padding:5px 9px;background:#061220c7;color:var(--cream);font-size:.65rem;letter-spacing:.12em}
.kp-facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-block:1px solid var(--line);padding:19px 0}
.kp-fact{padding:4px 19px;border-right:1px solid var(--line)}
.kp-fact:first-child{padding-left:0}.kp-fact:last-child{border:0}
.kp-fact dt{color:var(--teal-pale);font-size:.72rem;font-weight:700}
.kp-fact dd{font-family:"Shippori Mincho B1",serif;font-size:clamp(1.05rem,2.5vw,1.45rem);font-weight:800;color:var(--cream);margin-top:4px}
.kp-story{display:grid;grid-template-columns:.8fr 1.2fr;gap:45px;padding:40px 0}
.kp-story h2{font-family:"Shippori Mincho B1",serif;font-size:clamp(1.5rem,3vw,2.2rem);line-height:1.5;color:var(--cream)}
.kp-story p{margin-bottom:13px;color:var(--cream-soft);font-size:.94rem}.kp-story p:last-child{margin-bottom:0}
.kp-quote{margin-top:12px;color:var(--coral-soft);font-size:1rem;font-weight:700}
.kp-articles{background:var(--ink-deep);border-top:1px solid var(--line);padding:35px 0 50px;scroll-margin-top:86px}
.kp-sectionhead{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:19px}
.kp-sectionhead h2{font-family:"Shippori Mincho B1",serif;font-size:clamp(1.35rem,3vw,2rem);line-height:1.4}
.kp-sectionhead a{color:var(--teal-pale);font-size:.8rem;white-space:nowrap}
.kp-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.kp-main .kp-card{display:flex;flex-direction:column;overflow:hidden;min-width:0;background:#112b3a;border:1px solid var(--line);border-radius:6px;transition:border-color .18s}
.kp-main .kp-card:hover{border-color:var(--teal-pale)}
.kp-thumb{aspect-ratio:16/9;background:linear-gradient(145deg,#193b4b,#2d6470);overflow:hidden}
.kp-thumb img{display:block;width:100%;height:100%;object-fit:cover}
.kp-cardtext{padding:12px 14px 15px;display:flex;flex-direction:column;flex:1;min-width:0}
.kp-date{font:500 .74rem "JetBrains Mono",monospace;color:var(--teal-pale)}
.kp-card h3{font-size:.94rem;font-weight:700;line-height:1.6;color:var(--cream);margin:6px 0 10px;overflow-wrap:anywhere}
.kp-read{margin-top:auto;color:var(--coral-soft);font-size:.76rem;font-weight:700}
.kp-note{font-size:.8rem;color:var(--cream-soft);margin-bottom:14px}
@media(max-width:780px){
.kp-wrap{padding:0 16px}.kp-hero{grid-template-columns:1fr;gap:17px;padding:22px 0 24px}
.kp-portrait{grid-row:1;aspect-ratio:1.29}.kp-portrait img{top:-33%}
.kp-name{font-size:2.7rem;margin:10px 0 2px}.kp-roman{font-size:1.02rem}.kp-role{margin:10px 0 4px}.kp-intro{font-size:.87rem;line-height:1.7;margin:6px 0 13px}
.kp-btn{font-size:.81rem}.kp-facts{padding:14px 0}.kp-fact{padding:3px 10px}.kp-fact dd{font-size:1rem}.kp-fact dt{font-size:.68rem}
.kp-story{grid-template-columns:1fr;gap:14px;padding:25px 0}.kp-story h2{font-size:1.55rem}.kp-story p{font-size:.87rem;line-height:1.75;margin-bottom:10px}.kp-quote{font-size:.9rem;margin-top:7px}
.kp-articles{padding:27px 0 34px}.kp-sectionhead{margin-bottom:14px}.kp-cards{grid-template-columns:1fr;gap:9px}
.kp-main .kp-card{display:grid;grid-template-columns:minmax(96px,35%) minmax(0,1fr);align-items:center;min-height:109px}
.kp-thumb{height:100%;min-height:109px;aspect-ratio:auto}.kp-cardtext{padding:10px 11px}.kp-date{font-size:.68rem}.kp-card h3{font-size:.84rem;line-height:1.46;margin:5px 0 6px}.kp-read{font-size:.72rem}
}
@media(max-width:380px){.kp-wrap{padding:0 12px}.top-bar{gap:8px}.top-bar .logo .en{display:none}.sns-buttons{gap:10px;margin-right:0}}
@media(prefers-reduced-motion:reduce){.kp-main *{transition:none!important}}
</style>
</head>
<body class="ks-kiyama-page">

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
  </nav>
  <div class="sns-buttons">
    <a href="https://www.instagram.com/kansaisurfer.ks/" target="_blank" rel="noopener" aria-label="Instagram">
      <i class="fa-brands fa-instagram"></i>
    </a>
    <a href="https://facebook.com/kansaisurfer" target="_blank" rel="noopener" aria-label="Facebook">
      <i class="fa-brands fa-facebook"></i>
    </a>
  </div>
  <button class="hamburger" id="hamburger" aria-label="メニュー" type="button" aria-controls="mobileMenu" aria-expanded="false">
    <span></span><span></span><span></span>
  </button>
  <span class="tag-live" id="clockTag"><span class="dot"></span>LIVE --:--</span>
</header>
<div class="mobile-menu" id="mobileMenu">
  <div class="mm-section">メインメニュー</div>
  <a data-ks-forecast10-link="menu" href="/forecast-10day/"><span class="mm-left"><i class="fa-solid fa-calendar-week" aria-hidden="true"></i>9地点・10日間の波予報</span></a>
  <a href="/index.html"><span class="mm-left"><i class="fa-solid fa-house"></i>ホーム</span></a>
  <a href="/blog/index.php"><span class="mm-left"><i class="fa-solid fa-newspaper"></i>ブログ</span></a>
  <a href="/local-blog/" data-ks-local-blog-link><span class="mm-left"><i class="fa-solid fa-map-location-dot"></i>地域ブログ</span></a>
  <a href="https://suzuri.jp/kansaisurfer" target="_blank" rel="noopener"><span class="mm-left"><i class="fa-solid fa-shirt"></i>ショップ</span></a>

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
<div class="mm-section" data-ks-hokuriku-menu="1" style="font-size:12px">北陸エリア</div>
<a href="/hokuriku-mikuni-itsuki.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>三国五木</span></a>
<a href="/hokuriku-mikuni-shinko.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>三国新港</span></a>
<a href="/hokuriku-tokumitsu.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>徳光</span></a>
<a href="/hokuriku-ohama.html" style="font-size:13px;min-height:44px"><span class="mm-left"><i class="fa-solid fa-water" aria-hidden="true"></i>大浜（内灘）</span></a>
<div class="mm-section">その他</div>
  <a href="/about.html"><span class="mm-left"><i class="fa-solid fa-circle-info"></i>当サイトについて</span></a>
  <a href="/contact.html"><span class="mm-left"><i class="fa-solid fa-envelope"></i>お問い合わせ</span></a>
  <a href="https://kansai.rss7.net/secret/test.php"><span class="mm-left"><i class="fa-solid fa-lock"></i>SECRET MODE</span></a>
</div>
<main class="kp-main" id="main">
<div class="kp-wrap">
<section class="kp-hero" aria-labelledby="name">
<div class="kp-identity"><div class="kp-eyebrow">公式ライター・波予報担当</div><h1 id="name" class="kp-name">木山 誠</h1><p class="kp-roman">MAKOTO KIYAMA</p><p class="kp-role">Main Forecaster / Surf Writer</p><p class="kp-intro">大阪在住、サーフィン歴20年以上。朝のうねりと風を読み解き、今日の海選びに役立つ波情報をお届けします。</p><div class="kp-actions"><a class="kp-btn kp-primary" href="#articles">木山の記事を読む <span aria-hidden="true">↓</span></a><a class="kp-btn kp-secondary" href="https://www.facebook.com/mkkiyama" target="_blank" rel="noopener noreferrer">Facebook <span aria-hidden="true">↗</span></a></div></div>
<div class="kp-portrait"><img src="reference.jpg" alt="海を背景にサングラスをかけた木山誠" width="1024" height="683" fetchpriority="high"><span class="kp-portrait-note">KANSAI SURFER KS</span></div>
</section>
<dl class="kp-facts"><div class="kp-fact"><dt>サーフィン歴</dt><dd>20年以上</dd></div><div class="kp-fact"><dt>拠点</dt><dd>大阪</dd></div><div class="kp-fact"><dt>ホームポイント</dt><dd>磯ノ浦</dd></div></dl>
<section class="kp-story" aria-labelledby="story"><div><h2 id="story">海を愛し、波を読み、<br>仲間をつなぐ。</h2><div class="kp-quote">今日も良い波を！</div></div><div><p>木山 誠（きやま まこと）、52歳。関西サーファーKSの朝刊ライターとして、太平洋側から日本海側まで、定番9地点の波や風の変化を日々整理しています。</p><p>長年のサーフィン経験を活かし、海況の良し悪しを率直に伝えることを大切にしています。初心者にも分かりやすく、無理のない海選びをサポート。海への敬意とローカルルールを忘れず、安全第一の情報発信を心がけています。</p><p>関西サーファーKSのバーチャルライターとして、確認できた情報に基づいて記事を制作しています。</p></div></section>
</div>
<section class="kp-articles" id="articles"><div class="kp-wrap"><div class="kp-sectionhead"><h2><?= $live ? '木山の最新記事' : '木山の掲載記事' ?></h2><a href="/blog/index.php">全ブログへ →</a></div>
<?php if (!$live): ?><p class="kp-note">最新一覧を取得できなかったため、確認済みの記事を掲載しています。</p><?php endif; ?>
<div class="kp-cards">
<?php foreach ($articles as $a): ?>
<a class="kp-card" href="/blog/posts/<?= e($a['slug']) ?>.php"><div class="kp-thumb"><?php if ($a['thumb'] !== ''): ?><img src="/blog/<?= e($a['thumb']) ?>" alt="" width="640" height="360" loading="lazy" decoding="async"><?php endif; ?></div><div class="kp-cardtext"><time class="kp-date" datetime="<?= e($a['date']) ?>"><?= e(str_replace('-', '.', $a['date'])) ?></time><h3><?= e($a['title']) ?></h3><span class="kp-read">記事を読む →</span></div></a>
<?php endforeach; ?>
</div></div></section>
</main>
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
    <a href="https://kansai.rss7.net/local-blog/" data-ks-local-blog-legal><i class="fa-solid fa-map-location-dot" aria-hidden="true"></i> 地域ブログ</a>
    <a href="https://suzuri.jp/kansaisurfer" target="_blank" rel="noopener"><i class="fa-solid fa-shirt" aria-hidden="true"></i> ショップ</a>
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
  <details id="ks-sister-sites" data-ks-regional-sites="1">
    <summary>全国の波情報・関連サイト</summary>
    <ul>
      <li><a href="https://kanto.rss7.net/" rel="nofollow">関東サーファーKS</a></li>
      <li><a href="https://kyushu.rss7.net/" rel="nofollow">九州サーファーKS</a></li>
      <li><a href="https://okinawa.rss7.net/" rel="nofollow">沖縄サーファーKS</a></li>
      <li><a href="https://tohoku.rss7.net/" rel="nofollow">東北サーファーKS</a></li>
    </ul>
  </details>
  <div class="attr" data-ks-nakama-link="1" style="margin:8px 0 4px;font-size:0.68rem;letter-spacing:0.02em;line-height:1.5;">
    <a href="https://preview.surf-nakama-osaka.pages.dev/mypage/" target="_blank" rel="noopener" style="color:inherit;font-size:inherit;padding:4px 6px;">大阪サーフィン仲間募集</a>
  </div>
  <div class="attr">© 2026 関西サーファー.ks · MADE IN OSAKA</div>
<nav data-ks-hokuriku-footer="1" aria-label="北陸エリア" style="display:flex;flex-wrap:wrap;justify-content:center;gap:2px 10px;margin:4px auto 14px;padding:0 10px;font-size:.75rem;color:var(--cream-soft,#d3dce3)"><span style="color:var(--teal-pale,#7de2f5)">北陸エリア</span><a href="/hokuriku-mikuni-itsuki.html" style="color:inherit;padding:5px 4px">三国五木</a><a href="/hokuriku-mikuni-shinko.html" style="color:inherit;padding:5px 4px">三国新港</a><a href="/hokuriku-tokumitsu.html" style="color:inherit;padding:5px 4px">徳光</a><a href="/hokuriku-ohama.html" style="color:inherit;padding:5px 4px">大浜（内灘）</a></nav>
</footer>
<script>
(() => {
  const b=document.getElementById('hamburger'), m=document.getElementById('mobileMenu'), clock=document.getElementById('clockTag');
  if (!b || !m || !clock) return;
  function set(open){b.classList.toggle('active',open);m.classList.toggle('open',open);b.setAttribute('aria-expanded',String(open));}
  b.addEventListener('click',()=>set(!m.classList.contains('open')));
  m.addEventListener('click',e=>{if(e.target.closest('a'))set(false);});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&m.classList.contains('open')){set(false);b.focus();}});
  const mq=window.matchMedia('(min-width:901px)');mq.addEventListener('change',e=>{if(e.matches)set(false);});
  const fmt=new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  function tick(){clock.replaceChildren(Object.assign(document.createElement('span'),{className:'dot'}),document.createTextNode('LIVE '+fmt.format(new Date())+' JST'));}
  tick();setInterval(tick,15000);
})();
</script>
</body></html>

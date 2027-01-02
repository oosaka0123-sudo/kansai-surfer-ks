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
<meta name="theme-color" content="#10282d">
<style>
:root{color-scheme:light;--ink:#10282d;--muted:#53666a;--paper:#f7f6f0;--teal:#076b74;--line:#d9e0da}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Hiragino Kaku Gothic ProN","Yu Gothic",Meiryo,sans-serif;line-height:1.75}a{color:inherit;text-decoration:none}a:focus-visible{outline:3px solid #ecb86a;outline-offset:4px}img{display:block;max-width:100%}.wrap{max-width:1160px;margin:0 auto;padding:0 24px}
.sitebar{background:var(--ink);color:white}.sitebar .wrap{display:flex;justify-content:space-between;align-items:center;gap:15px;min-height:72px}.brand{font-weight:800;letter-spacing:.055em;display:flex;align-items:center;gap:11px;font-size:.93rem}.brand img{height:30px;width:auto}.nav{display:flex;gap:22px;font-size:.84rem;font-weight:700}.nav a:hover{text-decoration:underline}
.hero{display:grid;grid-template-columns:1fr 1.05fr;align-items:center;gap:clamp(30px,6vw,80px);padding:56px 0 50px}.eyebrow{display:flex;align-items:center;gap:10px;font-size:.77rem;letter-spacing:.14em;font-weight:800;color:var(--teal)}.eyebrow:before{content:"";width:25px;height:2px;background:var(--teal)}h1{font-size:clamp(3.4rem,6.4vw,6rem);line-height:1.05;letter-spacing:.045em;margin:19px 0 3px;font-weight:900}.roman{margin:0;color:#597074;font-size:clamp(1rem,2.1vw,1.5rem);letter-spacing:.12em;font-weight:600}.role{font-size:1.03rem;font-weight:800;margin:23px 0 5px}.intro{color:var(--muted);max-width:31rem;margin:12px 0 23px;font-size:.98rem}.actions{display:flex;flex-wrap:wrap;gap:10px}.btn{display:inline-flex;align-items:center;justify-content:center;gap:14px;padding:12px 19px;border-radius:4px;font-weight:800;font-size:.88rem;border:1px solid var(--ink);min-height:48px;transition:background .2s,color .2s}.primary{background:var(--ink);color:white}.primary:hover{background:var(--teal);border-color:var(--teal)}.secondary:hover{background:#e8eeea}.portrait{position:relative;border-radius:5px;overflow:hidden;aspect-ratio:1.08;background:#90b9c3;isolation:isolate}.portrait img{position:absolute;width:275%;max-width:none;height:auto;right:0;top:-25%;}.portrait-note{position:absolute;bottom:14px;right:17px;color:white;font-size:.73rem;font-weight:700;letter-spacing:.11em;text-shadow:0 1px 5px #243a3e;background:#10282dba;padding:5px 9px}
.facts{border-top:1px solid var(--line);border-bottom:1px solid var(--line);display:grid;grid-template-columns:repeat(3,1fr);padding:23px 0}.fact{padding:5px 24px;border-right:1px solid var(--line)}.fact:first-child{padding-left:0}.fact:last-child{border:0}.fact dt{color:var(--muted);font-weight:700;font-size:.77rem;letter-spacing:.06em}.fact dd{font-size:clamp(1.05rem,2.5vw,1.65rem);font-weight:800;margin:4px 0 0}.story{display:grid;grid-template-columns:.8fr 1.2fr;gap:70px;padding:58px 0}.story h2{font-size:clamp(1.7rem,3vw,2.45rem);line-height:1.45;margin:0;letter-spacing:.03em}.story p{margin:0 0 12px;color:#354c50;font-size:1rem}.story p:last-child{margin:0}.quote{font-size:1.05rem;color:var(--teal);font-weight:800;margin-top:18px}
.articles{background:#e9efec;padding:54px 0 64px}.sectionhead{display:flex;justify-content:space-between;align-items:end;margin-bottom:24px;gap:14px}.sectionhead h2{font-size:clamp(1.7rem,3vw,2.35rem);margin:0;line-height:1.3}.sectionhead a{font-size:.86rem;text-decoration:underline;font-weight:700}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.card{background:white;border:1px solid #d9e0db;border-radius:5px;overflow:hidden;display:flex;flex-direction:column;transition:transform .2s,box-shadow .2s}.card:hover{transform:translateY(-3px);box-shadow:0 8px 22px #10282d12}.thumb{aspect-ratio:16/9;background:linear-gradient(145deg,#16434b,#4c8c8d);overflow:hidden}.thumb img{width:100%;height:100%;object-fit:cover}.cardtext{padding:15px 17px 18px;display:flex;flex:1;flex-direction:column}.date{color:var(--teal);font-size:.78rem;font-weight:800;letter-spacing:.04em}.card h3{font-size:1rem;line-height:1.6;margin:7px 0 15px;overflow-wrap:anywhere}.read{margin-top:auto;color:var(--teal);font-size:.8rem;font-weight:800}.note{color:var(--muted);font-size:.84rem}.footer{background:var(--ink);color:#d8e5e2;padding:26px 0}.footer .wrap{display:flex;justify-content:space-between;gap:15px;flex-wrap:wrap;font-size:.8rem}.footer a{text-decoration:underline}
@media(max-width:780px){.wrap{padding:0 19px}.sitebar .wrap{min-height:62px}.nav{gap:13px}.nav a:first-child{display:none}.hero{grid-template-columns:1fr;gap:28px;padding:32px 0 29px}.portrait{grid-row:1;aspect-ratio:1.15}.portrait img{top:-25%}h1{font-size:3.7rem}.intro{font-size:.95rem}.facts{padding:15px 0}.fact{padding:3px 10px}.fact dd{font-size:1.1rem}.fact dt{font-size:.68rem}.story{grid-template-columns:1fr;gap:15px;padding:36px 0}.articles{padding:36px 0 45px}.cards{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.cardtext{padding:11px 12px 14px}.card h3{font-size:.9rem}.sectionhead{align-items:start}.sectionhead a{max-width:7em;text-align:right}}@media(max-width:375px){.wrap{padding:0 14px}.cards{grid-template-columns:1fr}.brand{font-size:.78rem}.nav{font-size:.78rem}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;scroll-behavior:auto!important}}
</style>
</head>
<body>
<header class="sitebar"><div class="wrap"><a class="brand" href="/"><img src="/img/logo-ks-white.png" alt="">関西サーファーKS</a><nav class="nav" aria-label="サイトナビ"><a href="/">ホーム</a><a href="/blog/index.php">ブログ</a><a href="/isonoura.html">磯ノ浦</a></nav></div></header>
<main>
<div class="wrap">
<section class="hero" aria-labelledby="name">
<div class="identity"><div class="eyebrow">公式ライター・波予報担当</div><h1 id="name">木山 誠</h1><p class="roman">MAKOTO KIYAMA</p><p class="role">Main Forecaster / Surf Writer</p><p class="intro">大阪在住、サーフィン歴20年以上。朝のうねりと風を読み解き、今日の海選びに役立つ波情報をお届けします。</p><div class="actions"><a class="btn primary" href="#articles">木山の記事を読む <span aria-hidden="true">↓</span></a><a class="btn secondary" href="https://www.facebook.com/mkkiyama" target="_blank" rel="noopener noreferrer">Facebook <span aria-hidden="true">↗</span></a></div></div>
<div class="portrait"><img src="reference.jpg" alt="海を背景にサングラスをかけた木山誠" width="1024" height="683" fetchpriority="high"><span class="portrait-note">KANSAI SURFER KS</span></div>
</section>
<dl class="facts"><div class="fact"><dt>サーフィン歴</dt><dd>20年以上</dd></div><div class="fact"><dt>拠点</dt><dd>大阪</dd></div><div class="fact"><dt>ホームポイント</dt><dd>磯ノ浦</dd></div></dl>
<section class="story" aria-labelledby="story"><div><h2 id="story">海を愛し、波を読み、<br>仲間をつなぐ。</h2><div class="quote">今日も良い波を！</div></div><div><p>木山 誠（きやま まこと）、52歳。関西サーファーKSの朝刊ライターとして、太平洋側から日本海側まで、定番9地点の波や風の変化を日々整理しています。</p><p>長年のサーフィン経験を活かし、海況の良し悪しを率直に伝えることを大切にしています。初心者にも分かりやすく、無理のない海選びをサポート。海への敬意とローカルルールを忘れず、安全第一の情報発信を心がけています。</p><p>関西サーファーKSのバーチャルライターとして、確認できた情報に基づいて記事を制作しています。</p></div></section>
</div>
<section class="articles" id="articles"><div class="wrap"><div class="sectionhead"><h2><?= $live ? '木山の最新記事' : '木山の掲載記事' ?></h2><a href="/blog/index.php">全ブログへ →</a></div>
<?php if (!$live): ?><p class="note">最新一覧を取得できなかったため、確認済みの記事を掲載しています。</p><?php endif; ?>
<div class="cards">
<?php foreach ($articles as $a): ?>
<a class="card" href="/blog/posts/<?= e($a['slug']) ?>.php"><div class="thumb"><?php if ($a['thumb'] !== ''): ?><img src="/blog/<?= e($a['thumb']) ?>" alt="" width="640" height="360" loading="lazy" decoding="async"><?php endif; ?></div><div class="cardtext"><time class="date" datetime="<?= e($a['date']) ?>"><?= e(str_replace('-', '.', $a['date'])) ?></time><h3><?= e($a['title']) ?></h3><span class="read">記事を読む →</span></div></a>
<?php endforeach; ?>
</div></div></section>
</main>
<footer class="footer"><div class="wrap"><span>© 関西サーファーKS</span><a href="/">関西サーファーKS トップページ</a></div></footer>
</body>
</html>

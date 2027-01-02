<?php
declare(strict_types=1);
ob_start();
require __DIR__ . '/../ks-morning-wave/profile/index.php';
$page = ob_get_clean();
function check(bool $condition, string $label): void {
    if (!$condition) { fwrite(STDERR, "FAIL: $label\n"); exit(1); }
    echo "PASS: $label\n";
}
$sample = tempnam(sys_get_temp_dir(), 'kiyama-profile');
$entry = ['status'=>'published','slug'=>'2027-01-02-wave-today-20270102','title'=>'波情報','htmlBody'=>'<p>おはようございます、木山です。</p>','thumb'=>'img/today.webp'];
$older = array_replace($entry, ['slug'=>'2027-01-01-wave-today-20270101','title'=>'<script>bad</script>','thumb'=>'../../private.png']);
$evening = array_replace($entry, ['slug'=>'2027-01-03-wave-forecast-20270104']);
$unrelated = array_replace($entry, ['slug'=>'2027-01-03-wave-today-20270103','htmlBody'=>'メンテナンス']);
$draft = array_replace($entry, ['slug'=>'2027-01-04-wave-today-20270104','status'=>'draft']);
$unsafe = array_replace($entry, ['slug'=>'2027-01-09-wave-today-20270108']);
file_put_contents($sample, json_encode([$older,$draft,$evening,$unsafe,$unrelated,$entry], JSON_UNESCAPED_UNICODE));
$articles=kiyama_articles($sample);
check(count($articles)===2, 'exclude drafts, evening, non-Kiyama and mismatched slug');
check($articles[0]['slug']===$entry['slug'], 'latest first');
check($articles[1]['thumb']==='', 'local safe thumbnails only');
check(e($articles[1]['title'])==='&lt;script&gt;bad&lt;/script&gt;', 'escaped title');
file_put_contents($sample, 'invalid');
check(kiyama_articles($sample)===[], 'invalid JSON fails closed');
unlink($sample);
check(str_contains($page,'www.facebook.com/mkkiyama'), 'Facebook link');
check(str_contains($page,'/blog/posts/2027-01-02-wave-today-20270102.php'), 'verified fallback article');
check(str_contains($page,'/kiyama/'), 'canonical URL');
check(str_contains($page,'/nami_common.css?v=1018'), 'shared production CSS');
check(str_contains($page,'<header class="top-bar">') && str_contains($page,'id="mobileMenu"'), 'canonical header and menu');
check(str_contains($page,'aria-controls="mobileMenu"') && str_contains($page,'/forecast-10day/'), 'accessible full navigation');
check(str_contains($page,'<footer>') && str_contains($page,'data-ks-regional-sites="1"') && str_contains($page,'data-ks-hokuriku-footer="1"'), 'canonical footer with regional links');
check(str_contains($page,'.kp-main{background:var(--ink);color:var(--cream)') && str_contains($page,'grid-template-columns:1fr;gap:9px'), 'dark site palette and compact mobile list');
check(!str_contains($page,'class="sitebar"') && !str_contains($page,'--paper:#f7f6f0'), 'old independent theme removed');

check(!str_contains($page,'バーチャルライター'), 'unrequested label removed');

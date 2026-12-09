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
    ?><!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title><?=ks_e($title)?></title><meta name="description" content="<?=ks_e($description)?>"><meta name="robots" content="<?=$index?'index,follow':'noindex,follow'?>"><link rel="canonical" href="<?=ks_e('https://kansai.rss7.net'.$canonical)?>"><meta property="og:type" content="website"><meta property="og:title" content="<?=ks_e($title)?>"><meta property="og:description" content="<?=ks_e($description)?>"><meta property="og:url" content="<?=ks_e('https://kansai.rss7.net'.$canonical)?>"><meta name="theme-color" content="#08151d"><link rel="stylesheet" href="/rider/style.css"></head><body><a class="skip" href="#main">本文へ</a><header class="site-header"><a class="brand" href="/" aria-label="関西サーファーKS トップ"><img src="/img/logo-ks-white.png" width="42" height="42" alt="KS"><span>KANSAI SURFER</span></a><nav aria-label="サイトナビゲーション"><a href="/rider/">TEAM RIDER</a><a href="/">波情報</a></nav></header><?php
}
function ks_footer():void{?><footer class="footer"><div><a href="/">KANSAI SURFER KS</a><span>© KANSAI SURFER KS</span></div><nav aria-label="フッター"><a href="/rider/">ライダー募集</a><a href="/about.html">当サイトについて</a><a href="/contact.html">お問い合わせ</a><a href="/privacy.html">プライバシー</a></nav></footer></body></html><?php }

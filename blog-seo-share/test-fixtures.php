<?php
declare(strict_types=1);
require __DIR__.'/patch.php';
[$script,$fixture,$preview]=$argv;
$source=file_get_contents($fixture);
$after=ks_index($source);
ks_require($source!==$after && $after===ks_index($after),'Blog index must change once only');
ks_require(substr_count($after,'class="ks-blog-share"')===1 && str_contains($after,'ブログを共有') &&
    str_contains($after,'リンクをコピー') && str_contains($after,'data-nosnippet'),'Share or snippet UI missing');
[$head,$body]=ks_head_parts($after);
ks_require(ks_attr(ks_tags($head,'link','rel','canonical')[0],'href')===KS_BLOG,'Wrong canonical URL');
foreach(['description','twitter:card','twitter:title','twitter:description','twitter:image'] as $k)
    ks_require(count(ks_tags($head,'meta','name',$k))===1,'Missing SEO '.$k);
foreach(['og:title','og:description','og:url','og:type','og:image','og:site_name'] as $k)
    ks_require(count(ks_tags($head,'meta','property',$k))===1,'Missing Open Graph '.$k);
preg_match_all('~<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>~s',$head,$json);
foreach($json[1] as $ld)json_decode($ld,true,512,JSON_THROW_ON_ERROR);
$oldLinks=static function($html){preg_match_all('~href="(posts/[^"]+\.php)"~u',$html,$m);return $m[1];};
ks_require($oldLinks($source)===$oldLinks($after)&&count($oldLinks($after))>0,'Changed the list of article links');
$tokens=static function($s){return array_values(array_filter(token_get_all($s),static fn($x)=>!is_array($x)||$x[0]!==T_INLINE_HTML));};
$withCode=str_replace(['</head>','<div id="postGrid" class="blog-grid">'],['</head><?php $heroFlag=true; ?>','<?php echo $category; ?><div id="postGrid" class="blog-grid">'],$source);
$patched=ks_index($withCode);
ks_require($tokens($withCode)===$tokens($patched),'Existing PHP tokens changed');
if(!is_dir($preview.'/blog'))mkdir($preview.'/blog',0777,true);
ks_require(file_put_contents($preview.'/blog/index.php',$after)===strlen($after),'Preview could not be written');
foreach(['ks-blog-share-v1.css','ks-blog-share-v1.js'] as $asset)ks_require(copy(__DIR__.'/'.$asset,$preview.'/blog/'.$asset),'Could not copy share asset');
echo 'PASS blog top only: SEO, share UI, existing PHP, unchanged '.count($oldLinks($after))." article links.\n";

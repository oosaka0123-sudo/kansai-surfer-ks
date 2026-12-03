<?php
declare(strict_types=1);

const KS_ORIGIN = 'https://kansai.rss7.net';
const KS_BLOG = KS_ORIGIN . '/blog/index.php';
const KS_DESCRIPTION = '関西近郊のサーフィン波予想、ローカルニュース、ポイントガイド、初心者向けの情報と道具レビューを掲載する関西サーファーKSのブログ。';
const KS_HOME = KS_ORIGIN . '/';
const KS_PNG = KS_ORIGIN . '/img/icon-512.png';
const KS_FLAG = '<!-- ks-blog-seo-share-v1 -->';
const KS_CSS = '<link rel="stylesheet" href="/blog/ks-blog-share-v1.css">';
const KS_JS = '<script defer src="/blog/ks-blog-share-v1.js"></script>';

function ks_require(bool $state, string $message): void {
    if (!$state) throw new RuntimeException($message);
}
function ks_esc(string $s): string {
    return htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5, 'UTF-8');
}
function ks_text(string $s): string {
    return trim(preg_replace('/\s+/u', ' ', html_entity_decode(strip_tags(str_replace(['<br>','<br />','<br/>'], ' ', $s)), ENT_QUOTES | ENT_HTML5, 'UTF-8')) ?? '');
}
function ks_once(string $s, string $marker, string $replacement): string {
    ks_require(substr_count($s,$marker)===1, "Unexpected markup: $marker");
    return str_replace($marker,$replacement,$s);
}
function ks_head_parts(string $s): array {
    ks_require(substr_count($s,'</head>')===1 && substr_count($s,'<head>')===1,'Expected exactly one literal head');
    [$before,$body]=explode('</head>',$s,2);
    return [$before,$body];
}
function ks_tags(string $html,string $tag,string $key,string $value): array {
    $needle='~<'.$tag.'\b[^>]*\b'.$key.'\s*=\s*(["\'])'.preg_quote($value,'~').'\1[^>]*>~i';
    $n=preg_match_all($needle,$html,$m);
    ks_require($n!==false,'Invalid meta pattern');
    return $m[0];
}
function ks_attr(string $tag,string $name): string {
    preg_match('~(?:^|\s)'.preg_quote($name,'~').'\s*=\s*(["\'])(.*?)\1~is',$tag,$m);
    return html_entity_decode($m[2]??'',ENT_QUOTES|ENT_HTML5,'UTF-8');
}
function ks_tag(string &$head,string $tag,string $key,string $value,string $field,string $data,bool $keep=false): void {
    $old=ks_tags($head,$tag,$key,$value);
    ks_require(count($old)<=1,"Duplicate meta $key=$value");
    $wanted='<'.$tag.' '.$key.'="'.ks_esc($value).'" '.$field.'="'.ks_esc($data).'">';
    if(!$old){$head.=$wanted;return;}
    if($keep && trim(ks_attr($old[0],$field))!=='') return;
    if(ks_attr($old[0],$field)!==$data) $head=ks_once($head,$old[0],$wanted);
}
function ks_meta(string &$head,string $name,string $value,bool $keep=false): void {
    ks_tag($head,'meta',str_starts_with($name,'og:')?'property':'name',$name,'content',$value,$keep);
}
function ks_canonical(string &$head,string $url): void {
    ks_tag($head,'link','rel','canonical','href',$url);
    ks_meta($head,'og:url',$url);
}
function ks_json(array $data): string {
    $s=json_encode($data,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_HEX_TAG|JSON_HEX_AMP|JSON_THROW_ON_ERROR);
    return '<script type="application/ld+json">'.$s.'</script>';
}
function ks_breadcrumb(): string {
    $crumbs=[['ホーム',KS_HOME],['関西サーファー ブログ',KS_BLOG]];
    $items=[];
    foreach($crumbs as $i=>$r)$items[]=['@type'=>'ListItem','position'=>$i+1,'name'=>$r[0],'item'=>$r[1]];
    return ks_json(['@context'=>'https://schema.org','@type'=>'BreadcrumbList','itemListElement'=>$items]);
}
function ks_share(string $title, string $url): string {
    return '<div class="ks-blog-share" data-ks-share-url="'.ks_esc($url).'" data-ks-share-title="'.ks_esc($title).'">'
        .'<button type="button" data-ks-share> <svg aria-hidden="true" focusable="false" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 15V3m-4 4 4-4 4 4M5 12v8h14v-8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        .'ブログを共有'.'</button>'
        .'<button type="button" data-ks-copy>リンクをコピー</button><span class="ks-share-status" role="status" aria-live="polite"></span>'
        .'<input type="url" class="ks-share-manual" readonly hidden aria-label="コピー用URL"></div>';
}
function ks_index_head(string $s): string {
    if(str_contains($s,KS_FLAG))return $s;
    [$h,$body]=ks_head_parts($s);
    $title='関西サーファーのブログ・ニュース | 関西サーファーKS';
    $h=ks_once($h,'<title>関西サーファー ブログ | 波報 NAMI REPORT</title>','<title>'.$title.'</title>');
    ks_canonical($h,KS_BLOG);
    foreach(['description'=>KS_DESCRIPTION,'og:title'=>$title,'og:description'=>KS_DESCRIPTION,'og:type'=>'website',
        'og:site_name'=>'関西サーファーKS','og:image'=>KS_PNG,'og:image:alt'=>'関西サーファーKSのロゴ',
        'twitter:card'=>'summary','twitter:title'=>$title,'twitter:description'=>KS_DESCRIPTION,'twitter:image'=>KS_PNG] as $name=>$v)
        ks_meta($h,$name,$v);
    $h.=KS_FLAG.KS_CSS.KS_JS.ks_json(['@context'=>'https://schema.org','@type'=>'CollectionPage',
        '@id'=>KS_BLOG,'url'=>KS_BLOG,'name'=>$title,'description'=>KS_DESCRIPTION,'inLanguage'=>'ja'])
        .ks_breadcrumb();
    return $h.'</head>'.$body;
}
function ks_index_intro(string $s): string {
    $title='関西サーファーのブログ・ニュース | 関西サーファーKS';
    $lead='<p class="blog-lead">週末波予想、ローカルニュース、ポイントガイド、サーフトリップ、道具レビュー。関西サーファーのための読み物をここに蓄積していきます。</p>';
    $newLead='<p class="blog-lead">'.KS_DESCRIPTION.' 当日の波情報は<a href="/">波情報トップ</a>で確認できます。</p>';
    return ks_once($s,$lead,$newLead.ks_share($title,KS_BLOG));
}
function ks_index(string $s): string {
    if(str_contains($s,KS_FLAG))return $s;
    $tokens=token_get_all($s);
    $hero='<p class="blog-lead">週末波予想、ローカルニュース、ポイントガイド、サーフトリップ、道具レビュー。関西サーファーのための読み物をここに蓄積していきます。</p>';
    $grid='<div id="postGrid" class="blog-grid">';
    $main='<main class="blog-container">';
    $markers=['head'=>'</head>','hero'=>$hero,'grid'=>$grid,'main'=>$main,'footer'=>'</body>'];
    $counts=array_fill_keys(array_keys($markers),0);
    foreach($tokens as $t){
        if(is_array($t)&&$t[0]===T_INLINE_HTML)
            foreach($markers as $k=>$marker)$counts[$k]+=substr_count($t[1],$marker);
    }
    ks_require($counts['head']===1,'Blog index head is not a single literal HTML anchor');
    $shareAt=$counts['hero']===1?'hero':($counts['main']===1?'main':'footer');
    ks_require($counts[$shareAt]===1,'No safe share position in index literal HTML');
    $snippetAt=$counts['grid']===1?'grid':($counts['main']===1?'main':null);
    $title='関西サーファーのブログ・ニュース | 関西サーファーKS';
    $share=ks_share($title,KS_BLOG,false);
    $new='';
    foreach($tokens as $t){
        $v=is_array($t)?$t[1]:$t;
        if(is_array($t)&&$t[0]===T_INLINE_HTML){
            if(str_contains($v,'</head>'))$v=ks_index_head($v);
            if($shareAt==='hero'&&str_contains($v,$hero))$v=ks_index_intro($v);
            if(str_contains($v,$main)&&($shareAt==='main'||$snippetAt==='main')){
                $replacement=$snippetAt==='main'?'<main class="blog-container" data-nosnippet>':$main;
                if($shareAt==='main')$replacement.=$share;
                $v=ks_once($v,$main,$replacement);
            }
            if($snippetAt==='grid'&&str_contains($v,$grid))
                $v=ks_once($v,$grid,'<div id="postGrid" class="blog-grid" data-nosnippet>');
            if($shareAt==='footer'&&str_contains($v,'</body>'))
                $v=ks_once($v,'</body>','<div class="blog-container">'.$share.'</div></body>');
        }
        $new.=$v;
    }
    return $new;
}

function ks_buffer_block(): string {
    $previous='<title>関西サーファー ブログ | 波報 NAMI REPORT</title>';
    $preview=ks_index_head('<head>'.$previous.'</head>');
    $newTitle='<title>関西サーファーのブログ・ニュース | 関西サーファーKS</title>';
    $addition=substr($preview,strlen('<head>'.$newTitle),-strlen('</head>'));
    $lead='<p class="blog-lead">週末波予想、ローカルニュース、ポイントガイド、サーフトリップ、道具レビュー。関西サーファーのための読み物をここに蓄積していきます。</p>';
    $grid='<div id="postGrid" class="blog-grid">';
    $pairs=[
      $previous=>$newTitle,
      '</head>'=>$addition.'</head>',
      $lead=>ks_index_intro($lead),
      $grid=>'<div id="postGrid" class="blog-grid" data-nosnippet>'
    ];
    return "\n/* KS_BLOG_TOP_RENDER_V1_START */\n"
      .'ob_start(static function (string $buffer): string {'
      ."\n    try {\n        \$pairs = ".var_export($pairs,true).";\n"
      .<<<'FILTER'
        foreach ($pairs as $before => $after) {
            if (substr_count($buffer, $before) !== 1) return $buffer;
        }
        return strtr($buffer, $pairs);
    } catch (\Throwable $error) {
        return $buffer;
    }
});
FILTER
      ."\n/* KS_BLOG_TOP_RENDER_V1_END */\n";
}
function ks_source(string $raw): string {
    $code=token_get_all($raw);
    $start=$code[0]??null;
    ks_require(is_array($start)&&$start[0]===T_OPEN_TAG&&str_starts_with($raw,$start[1]),'Expected PHP entry at byte zero');
    ks_require(!str_contains($raw,'KS_BLOG_TOP_RENDER_V1'),'Already patched source');
    foreach($code as $t){
        if(!is_array($t))continue;
        ks_require(!in_array($t[0],[T_DECLARE,T_NAMESPACE,T_HALT_COMPILER],true),'Unexpected PHP source prologue');
        if($t[0]===T_STRING)ks_require(preg_match('/^ob_/i',$t[1])!==1,'Existing buffer logic in the index');
    }
    ks_require(stripos($raw,'content-length')===false,'Index explicitly handles Content-Length');
    ks_require(preg_match('~require_once\s*(?:\(\s*)?__DIR__\s*\.\s*([\'"])/common\.php\1~i',$raw)===1
        || preg_match('~require_once[^;]{0,100}common\.php~i',$raw)===1,
        'Expected existing common.php reference');
    return substr_replace($raw,ks_buffer_block(),strlen($start[1]),0);
}
function ks_source_undo(string $raw): string {
    return ks_once($raw,ks_buffer_block(),'');
}
if(isset($argv[0])&&realpath($argv[0])===__FILE__){
    ks_require(in_array(count($argv),[3,4],true),'Usage: php blog-seo-share/patch.php INPUT OUTPUT [source|undo]');
    [$unused,$input,$output]=$argv;
    $data=file_get_contents($input);
    ks_require(is_string($data)&&strlen($data)<4_000_000,'Input missing or oversized');
    $out=match($argv[3]??'html'){'html'=>ks_index($data),'source'=>ks_source($data),'undo'=>ks_source_undo($data),default=>throw new RuntimeException('Unexpected patch mode')};
    ks_require(file_put_contents($output,$out)===strlen($out),'Write failed');
}

<?php
/**
 * Preview-only renderer for the next Kansai wave-blog article.
 * Call after loading the existing /blog/common.php functions. This file
 * never reads credentials, makes network requests, or publishes content.
 */
declare(strict_types=1);

function ks_next_escape(string $text): string {
    return htmlspecialchars($text, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function ks_next_prose($value): string {
    if (!is_string($value) || !preg_match('//u', $value) ||
        preg_match('~RSS|https?://|<[^>]+>|出典|でんがな|[0-9]+(?:\.[0-9]+)?\s*m\s*[／/]\s*[0-9]+(?:\.[0-9]+)?\s*秒~iu', $value)) {
        throw new InvalidArgumentException('Public prose contains an internal source, markup, or forced dialect.');
    }
    return trim($value);
}

function ks_next_slug($value): string {
    if (!is_string($value) || !preg_match('/\A[a-z0-9][a-z0-9-]{5,90}\z/D', $value)) {
        throw new InvalidArgumentException('Invalid article slug.');
    }
    return $value;
}

function ks_next_day($value): string {
    if (!is_string($value) || !preg_match('/\A[0-9]{4}-[0-9]{2}-[0-9]{2}\z/D', $value)) {
        throw new InvalidArgumentException('Invalid article date.');
    }
    $d = DateTimeImmutable::createFromFormat('!Y-m-d', $value, new DateTimeZone('Asia/Tokyo'));
    if (!$d || $d->format('Y-m-d') !== $value) {
        throw new InvalidArgumentException('Invalid calendar date.');
    }
    return $value;
}


/**
 * The preview/publishing caller may pass editorial published_at / updated_at
 * (RFC3339 with explicit offset), or a verified date-only published_date.
 * These are persisted publication metadata, never fields sourced from model
 * prose, the forecast generation instant, render time, or filesystem mtime.
 */
function ks_next_editorial_datetime($value): ?DateTimeImmutable {
    if (!is_string($value) || !preg_match('/\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)\z/D', $value)) {
        return null;
    }
    $canonical = substr($value,-1) === 'Z' ? substr($value,0,-1).'+00:00' : $value;
    $result = DateTimeImmutable::createFromFormat('!Y-m-d\TH:i:sP', $canonical);
    return $result && $result->format('Y-m-d\TH:i:sP') === $canonical ? $result : null;
}

function ks_next_timestamp(array $draft, string $legacyDate): string {
    $published = ks_next_editorial_datetime($draft['published_at'] ?? null);
    $modified = ks_next_editorial_datetime($draft['updated_at'] ?? null);
    $timestamp = $modified && (!$published || $modified >= $published) ? $modified : $published;
    if ($timestamp) {
        $jst = $timestamp->setTimezone(new DateTimeZone('Asia/Tokyo'));
        return '<span>最終更新：<time datetime="'.ks_next_escape($jst->format(DATE_ATOM)).'">'.
            ks_next_escape($jst->format('n/j H:i')).'（JST）</time></span>';
    }
    $date = isset($draft['published_date']) ? ks_next_day($draft['published_date']) : $legacyDate;
    return '<time datetime="'.ks_next_escape($date).'">'.ks_next_escape(str_replace('-', '.', $date)).'</time>';
}

function ks_next_related(array $items, string $self): string {
    $seen = [$self => true];
    $cards = [];
    foreach ($items as $x) {
        if (!is_array($x) || ($x['status'] ?? '') !== 'published' || ($x['category'] ?? '') !== '波予報') {
            continue;
        }
        $slug = ks_next_slug($x['slug'] ?? '');
        if (isset($seen[$slug])) {
            continue;
        }
        $seen[$slug] = true;
        $date = ks_next_day(str_replace('.', '-', (string)($x['date'] ?? '')));
        $title = ks_next_prose($x['title'] ?? '');
        $thumb = (string)($x['thumb'] ?? '');
        if (!preg_match('~\Aimg/[A-Za-z0-9_-]+\.(?:png|jpg|jpeg|webp)\z~D', $thumb)) {
            $thumb = 'img/noimage.jpg';
        }
        if ($title === '') {
            continue;
        }
        $escape = 'ks_next_escape';
        $cards[] = '<a class="blog-card" href="'.$escape($slug).'.php"><img class="blog-thumb" src="../'.$escape($thumb).'" alt="'.$escape($title).'" loading="lazy"><div class="blog-card-body"><div class="blog-meta"><span class="blog-badge hot">波予報</span></div><h3>'.$escape($title).'</h3></div></a>';
        if (count($cards) === 4) {
            break;
        }
    }
    return $cards ? '<section id="ks-related-posts"><h2>関連記事</h2><div class="blog-grid">'.implode('', $cards).'</div></section>' : '';
}

function ks_next_article(array $draft, array $related): string {
    $slug = ks_next_slug($draft['slug'] ?? '');
    $date = ks_next_day($draft['date'] ?? '');
    $title = ks_next_prose($draft['title'] ?? '');
    $opening = ks_next_prose($draft['opening'] ?? '');
    if ($title === '' || $opening === '') {
        throw new InvalidArgumentException('A title and natural editorial opening are required.');
    }
    $blocks = ['<p>'.ks_next_escape($opening).'</p>'];
    foreach (($draft['paragraphs'] ?? []) as $line) {
        $line = ks_next_prose($line);
        if ($line !== '') {
            $blocks[] = '<p>'.ks_next_escape($line).'</p>';
        }
    }
    $spots = [];
    foreach (($draft['spots'] ?? []) as $s) {
        if (!is_array($s) || !in_array(($s['kind'] ?? ''), ['point-observation','point-forecast'], true) ||
            ($s['verified'] ?? false) !== true || ($s['target_date'] ?? '') !== $date ||
            !preg_match('~\Ahttps://[A-Za-z0-9.-]+(?:[/?#][^\s<>]*)?\z~D', (string)($s['evidence_uri'] ?? ''))) {
            throw new InvalidArgumentException('Unverified, other-date, or area-level values cannot be rendered under a beach name.');
        }
        $label = ks_next_prose($s['name'] ?? '');
        $line = ks_next_prose($s['summary'] ?? '');
        if ($label === '' || $line === '' || mb_strlen($line,'UTF-8') > 95) {
            throw new InvalidArgumentException('Missing or overlong point-specific summary.');
        }
        $kind = $s['kind']==='point-observation'?'観測':'予報';
        $spots[] = '<li><strong>'.ks_next_escape($label).'</strong>：'.ks_next_escape($line).'（'.$kind.'）</li>';
    }
    if ($spots) {
        $blocks[] = '<h2>ポイント別</h2><ul>'.implode('', $spots).'</ul>';
    }
    $alert = ks_next_prose($draft['alert'] ?? '');
    if ($alert !== '') {
        $blocks[] = '<p class="ks-next-alert">'.ks_next_escape($alert).'</p>';
    }
    return '<main class="article-wrap ks-next-article"><p class="blog-meta ks-next-timestamp">'.ks_next_timestamp($draft, $date).'</p><article><h1>'.ks_next_escape($title).'</h1>'.implode('', $blocks).'</article></main>'.ks_next_related($related,$slug);
}

function ks_next_capture(string $fn, ...$args): string {
    ob_start();
    try {
        $value = $fn(...$args);
        $printed = (string)ob_get_contents();
    } finally {
        ob_end_clean();
    }
    return $printed.(is_string($value) ? $value : '');
}

function ks_next_page(array $draft, array $related): string {
    $body = ks_next_article($draft, $related);
    $head = ks_next_capture('ks_head', $draft['title'], '../../', '/blog/blog_cms.css');
    if (stripos($head,'</head>') === false) {
        throw new RuntimeException('The shared header head contract changed.');
    }
    $css = '<style>.ks-next-article,#ks-related-posts{max-width:860px;margin:2rem auto;padding:0 20px;overflow-wrap:anywhere}#ks-related-posts .blog-grid{grid-template-columns:repeat(2,minmax(0,1fr))}#ks-related-posts .blog-grid{min-width:0}</style>';
    $head = str_ireplace('</head>', $css.'</head>', $head);
    return (stripos($head,'<html')===false ? '<!doctype html><html lang="ja">' : '').$head.
        (stripos($head,'<body')===false ? '<body>' : '').
        ks_next_capture('ks_header','../../','blog').$body.ks_next_capture('ks_footer','../../').
        ks_next_capture('ks_common_js').'</body></html>';
}
